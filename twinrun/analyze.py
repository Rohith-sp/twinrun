"""Conservative fixed-format COBOL analysis, not a compiler.

All line coordinates refer to expanded_source; source_map links them to uploads.
Unknown syntax is retained in unsupported, never interpreted as supported code.
"""

from pathlib import Path
from decimal import Decimal
import re

from twinrun.runtime import parse_pic


_NAME = r"[A-Z][A-Z0-9-]*"
# Paragraph names may start with a digit (0000-MAIN) but need at least one letter.
_PARA = r"(?=[A-Z0-9-]*[A-Z])[A-Z0-9][A-Z0-9-]*"
_LITERAL = r"""'(?:[^']|'')*'|"(?:[^"]|"")*" """
_QUOTED = re.compile(_LITERAL.strip())
_TOKEN = re.compile(r"""'(?:[^']|'')*'|"(?:[^"]|"")*"|[A-Za-z][A-Za-z0-9-]*|(?=[A-Za-z0-9-]*[A-Za-z])\d[A-Za-z0-9-]*|[+-]?\d+(?:\.\d+)?|>=|<=|<>|\*\*|[=<>+*/(),.:-]""")
_VERBS = {
    "MOVE", "COMPUTE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE", "IF", "ELSE",
    "END-IF", "EVALUATE", "WHEN", "END-EVALUATE", "PERFORM", "END-PERFORM",
    "READ", "WRITE", "OPEN", "CLOSE", "STRING", "UNSTRING", "END-STRING",
    "END-UNSTRING", "INITIALIZE", "DISPLAY", "STOP", "GOBACK", "CONTINUE",
    "EXIT", "END-READ", "END-COMPUTE", "END-ADD", "END-SUBTRACT", "END-MULTIPLY", "END-DIVIDE",
}
_UNSUPPORTED_VERBS = {"EXEC", "CALL", "SORT", "MERGE", "GO", "ALTER", "INSPECT",
                      "ACCEPT", "DELETE", "REWRITE", "START", "SEARCH", "SET"}


def _code(line):
    return line[7:72].strip() if len(line) >= 7 else ""


def _mask(text):
    return _QUOTED.sub(lambda m: " " * len(m.group()), text).upper()


def _expand(source, copybooks, stack=(), origin="<source>"):
    output, mapping = [], []
    for number, line in enumerate(source.splitlines(), 1):
        text = _code(line)
        if len(line) > 6 and line[6] not in "*/" and re.match(r"COPY\b", text, re.I):
            match = re.fullmatch(r"""COPY\s+(['"]?)([A-Za-z0-9_.-]+)\1\s*\.""", text, re.I)
            if not match or match[2] in {".", ".."} or ".." in match[2]:
                raise ValueError(f"unsupported COPY syntax at {origin}:{number}: {text}")
            name = match[2]
            key = name.upper()
            if key in stack or len(stack) >= 32:
                raise ValueError(f"cyclic or excessively nested COPY copybook {name} at line {number}")
            content, book_origin = None, name
            if isinstance(copybooks, dict):
                candidates = {key, key + ".CPY", key + ".CBL"}
                for book, value in copybooks.items():
                    if str(book).upper() in candidates:
                        if content is not None:
                            raise ValueError(f"ambiguous copybook {name} at line {number}")
                        if not isinstance(value, str):
                            raise ValueError(f"copybook {name} must contain source text")
                        content, book_origin = value, str(book)
            elif copybooks is not None:
                root = Path(copybooks).resolve()
                candidates = {key, key + ".CPY", key + ".CBL"}
                if root.is_dir():
                    for entry in root.iterdir():
                        if entry.name.upper() in candidates and entry.is_file():
                            if not entry.resolve().is_relative_to(root):
                                raise ValueError(f"COPY copybook escapes directory: {name}")
                            if content is not None:
                                raise ValueError(f"ambiguous copybook {name} at line {number}")
                            content, book_origin = entry.read_text(), entry.name
            if content is None:
                raise ValueError(f"missing copybook {name} at {origin}:{number} (COPY)")
            expanded, locations = _expand(content, copybooks, (*stack, key), book_origin)
            output.extend(expanded)
            mapping.extend(locations)
        else:
            output.append(line)
            mapping.append({"file": origin, "line": number})
    if len(output) > 100000:
        raise ValueError("COPY expansion exceeds 100000 lines")
    return output, mapping


def analyze(source: str, copybooks: Path | dict | None = None) -> dict:
    lines, mapping = _expand(source, copybooks)
    statements = [(i, _code(line)) for i, line in enumerate(lines, 1)
                  if len(line) >= 7 and line[6] not in "*/" and _code(line)]
    if not any(re.fullmatch(r"IDENTIFICATION\s+DIVISION\.", text, re.I) for _, text in statements):
        raise ValueError("not recognisable fixed-format COBOL: missing IDENTIFICATION DIVISION")
    procedure_line = next((i for i, text in statements
                           if re.fullmatch(r"PROCEDURE\s+DIVISION(?:\s+.*)?\.", text, re.I)), None)
    if procedure_line is None:
        raise ValueError("missing PROCEDURE DIVISION")
    report = {"expanded_source": "\n".join(lines) + "\n", "source_map": mapping,
              "paragraphs": [], "hazards": [], "calls": [], "unsupported": [],
              "data": [], "data_tree": [], "conditions": [], "fallthrough": [], "ast": [],
              "files": []}
    unsupported, hazards = report["unsupported"], report["hazards"]

    def reject(line, construct, paragraph=None, reason=None):
        item = {"line": line, "construct": construct, "paragraph": paragraph}
        if reason:
            item["reason"] = reason
        if item not in unsupported:
            unsupported.append(item)

    def hazard(kind, line, paragraph, reason):
        if any(h["kind"] == kind and h["line"] == line and h["paragraph"] == paragraph for h in hazards):
            return
        hazards.append({"id": f"H{len(hazards) + 1:04}", "kind": kind, "class": kind,
                        "line": line, "line_start": line, "line_end": line,
                        "paragraph": paragraph, "reason": reason})

    # Group the data descriptions; line wrapping at token boundaries is supported.
    entries = []
    in_data = False
    entry = None
    fd_name = None
    select_entry = None
    select_lines = set()
    for line, text in statements:
        if line >= procedure_line:
            break
        if re.match(r"SELECT\b", text, re.I):
            if select_entry:
                reject(select_entry[0], "SELECT SYNTAX")
            select_entry = [line, text]
            select_lines.add(line)
        elif select_entry:
            select_entry[1] += " " + text
            select_lines.add(line)
        if select_entry and select_entry[1].rstrip().endswith("."):
            declaration = select_entry[1].rstrip(".")
            match = re.fullmatch(
                rf"SELECT\s+({_NAME})\s+ASSIGN(?:\s+TO)?\s+"
                rf"""('(?:[^']|'')*'|"(?:[^"]|"")*"|{_NAME})"""
                rf"(?:\s+ORGANIZATION(?:\s+IS)?\s+(LINE\s+SEQUENTIAL|SEQUENTIAL))?"
                rf"(?:\s+ACCESS\s+MODE(?:\s+IS)?\s+SEQUENTIAL)?"
                rf"(?:\s+FILE\s+STATUS(?:\s+IS)?\s+({_NAME}))?", declaration, re.I)
            if not match:
                reject(select_entry[0], "SELECT SYNTAX",
                       reason="Only SEQUENTIAL and LINE SEQUENTIAL SELECT declarations are validated.")
            else:
                report["files"].append({"name": match[1].upper(), "assign": match[2],
                                        "organization": " ".join((match[3] or "SEQUENTIAL").upper().split()),
                                        "status": match[4].upper() if match[4] else None,
                                        "line": select_entry[0], "record": None})
            select_entry = None
    if select_entry:
        reject(select_entry[0], "SELECT SYNTAX", reason="Unterminated SELECT declaration.")
    for line, text in statements:
        upper = _mask(text)
        if line >= procedure_line:
            break
        if upper == "DATA DIVISION.":
            in_data = True
            continue
        if re.search(r"\bFILE\s+STATUS\b", upper):
            hazard("FILE_STATUS", line, None, "Sequential file status must be checked.")
        if re.search(r"\b(INDEXED|RELATIVE|RANDOM|DYNAMIC)\b", upper):
            reject(line, "FILE ORGANIZATION", reason="Only sequential I/O is implemented.")
        if not in_data:
            declarative = (
                r"IDENTIFICATION\s+DIVISION\.|ENVIRONMENT\s+DIVISION\.|"
                r"INPUT-OUTPUT\s+SECTION\.|FILE-CONTROL\.|"
                rf"PROGRAM-ID\.\s+{_NAME}\.|"
                r"(?:AUTHOR|INSTALLATION|DATE-WRITTEN|DATE-COMPILED|SECURITY)\.(?:\s+.*)?"  # documentation paragraphs
            )
            if line not in select_lines and not re.fullmatch(declarative, text, re.I):
                reject(line, "DECLARATIVE SYNTAX", reason="Unvalidated pre-DATA declaration.")
            continue
        if re.fullmatch(r"(FILE|WORKING-STORAGE)\s+SECTION\.", upper):
            if entry:
                entries.append(entry)
                entry = None
            fd_name = None
            continue
        if re.search(r"\bSECTION\.", upper) or upper.startswith(("FD ", "SD ")):
            if entry:
                entries.append(entry)
                entry = None
            if not upper.startswith("FD "):
                reject(line, text.rstrip(".").upper())
            else:
                fd = re.fullmatch(rf"FD\s+({_NAME})\.", upper)
                if fd:
                    fd_name = fd[1]
                else:
                    reject(line, "FD SYNTAX", reason="FD clauses beyond a file name are not validated.")
            continue
        if re.match(r"\d{2}\s+", text):
            if entry:
                entries.append(entry)
            entry = [line, text, fd_name]
        elif entry and not entry[1].rstrip().endswith("."):
            entry[1] += " " + text
        else:
            reject(line, text.split()[0].upper(), reason="Unrecognised data description.")
    if entry:
        entries.append(entry)
    offset, groups = 0, []
    names = set()
    for line, text, file_name in entries:
        match = re.fullmatch(rf"(\d{{2}})\s+({_NAME}|FILLER)(?:\s+(.*?))?\.?", text.upper())
        if not match:
            reject(line, "DATA DESCRIPTION")
            offset = None
            continue
        level, name, clauses = int(match[1]), match[2], (match[3] or "").rstrip(".")
        if level == 88:
            value_atom = rf"""(?:'(?:[^']|'')*'|"(?:[^"]|"")*"|[+-]?\d+(?:\.\d+)?|ZERO|ZEROS|ZEROES|SPACE|SPACES)"""
            value_range = rf"{value_atom}(?:\s+(?:THRU|THROUGH)\s+{value_atom})?"
            if not re.fullmatch(rf"VALUE(?:S)?(?:\s+IS)?\s+{value_range}(?:\s+{value_range})*", clauses):
                reject(line, "88 CONDITION")
            report["conditions"].append({"name": name, "line": line, "parent": report["data"][-1]["name"]
                                         if report["data"] else None,
                                         "value": text[match.start(3):match.end(3)].rstrip(".") if match[3] else ""})
            continue
        if level in {66, 78} or not (1 <= level <= 49 or level == 77):
            reject(line, f"LEVEL {level}")
            offset = None
            continue
        if level == 1 and file_name:
            file = next((f for f in report["files"] if f["name"] == file_name), None)
            if file is None:
                reject(line, "UNRESOLVED FD", reason=f"No SELECT for {file_name}.")
            elif file["record"] is not None:
                reject(line, "MULTIPLE FILE RECORDS")
            else:
                file["record"] = name
        while groups and groups[-1]["level"] >= level:
            group = groups.pop()
            group["length"] = offset - group["offset"] if offset is not None and group["offset"] is not None else None
        pic_match = re.search(r"\bPIC(?:TURE)?(?:\s+IS)?\s+([A-Z0-9()+.]+)", clauses)
        usage_match = re.search(r"\b(COMP(?:UTATIONAL)?(?:-[135])?|PACKED-DECIMAL|BINARY|DISPLAY)\b", clauses)
        usage = usage_match[1] if usage_match else "DISPLAY"
        usage = {"COMPUTATIONAL-3": "COMP-3", "PACKED-DECIMAL": "COMP-3",
                 "COMP": "BINARY", "COMPUTATIONAL": "BINARY"}.get(usage, usage)
        occurs_match = re.search(r"\bOCCURS\s+(\d+)(?:\s+TIMES)?", clauses)
        occurs = int(occurs_match[1]) if occurs_match else 1
        item = {"name": name, "line": line, "level": level, "pic": pic_match[1] if pic_match else None,
                "usage": usage, "offset": offset, "length": 0, "occurs": occurs,
                "parent": groups[-1]["name"] if groups else None}
        tree_node = dict(item, children=[])
        if groups:
            groups[-1]["children"].append(tree_node)
        else:
            report["data_tree"].append(tree_node)
        bad = False
        if name in names and name != "FILLER":
            reject(line, "QUALIFIED DATA NAME", reason="Duplicate names require qualification.")
            bad = True
        names.add(name)
        if "REDEFINES" in clauses:
            hazard("REDEFINES", line, None, "Aliased storage requires shared bytes, not independent Python values.")
            item["redefines"] = re.search(rf"\bREDEFINES\s+({_NAME})", clauses)[1]
        if "SIGN" in clauses:
            hazard("SIGN", line, None, "Explicit sign representation is dialect-dependent.")
            reject(line, "SIGN CLAUSE")
            bad = True
        if re.search(r"\b(DEPENDING|JUSTIFIED|SYNC|SYNCHRONIZED|EXTERNAL|GLOBAL|BASED)\b", clauses):
            reject(line, "DATA CLAUSE", reason="Variable or dialect-specific layout is unsupported.")
            bad = True
        if not 1 <= occurs <= 4096:
            reject(line, "OCCURS")
            bad = True
        # Reject clauses not consumed by the bounded grammar, including edited PIC.
        remaining = clauses
        for pattern in (r"\bPIC(?:TURE)?(?:\s+IS)?\s+[A-Z0-9()+.]+",
                        r"\bUSAGE(?:\s+IS)?\s+", r"\bCOMP(?:UTATIONAL)?(?:-[135])?\b",
                        r"\bPACKED-DECIMAL\b|\bBINARY\b|\bDISPLAY\b",
                        r"\bOCCURS\s+\d+(?:\s+TIMES)?",
                        rf"\bREDEFINES\s+{_NAME}", r"\bVALUE(?:\s+IS)?\s+.*"):
            remaining = re.sub(pattern, "", remaining)
        if remaining.strip():
            reject(line, "DATA CLAUSE", reason=f"Unsupported data clause: {remaining.strip()}")
            bad = True
        if pic_match:
            try:
                pic = parse_pic(pic_match[1], usage)
                item["digits"], item["scale"], item["signed"] = pic.digits, pic.scale, pic.signed
                item["length"] = pic.length * occurs
                if pic.signed:
                    hazard("SIGN", line, None, "Signed field requires sign-preserving assignment.")
                if usage == "COMP-3":
                    hazard("PACKED", line, None, "Packed decimal digits and sign nibble require a codec.")
                if usage == "BINARY":
                    if file_name:
                        reject(line, "BINARY", reason="BINARY is not supported in file records.")
                        bad = True
                    hazard("BINARY", line, None, "Binary storage truncates to the PIC digits; GnuCOBOL default.")
                if pic.digits == 8 or re.search(r"DATE|YYYY|YYMM|MMDD", name):
                    hazard("DATE", line, None, "Date-like field requires calendar and format checks.")
            except ValueError as exc:
                reject(line, usage if usage != "DISPLAY" else "PIC", reason=str(exc))
                bad = True
            if bad:
                item["offset"], item["length"], offset = None, None, None
            elif offset is not None:
                offset += item["length"]
            report["data"].append(item)
            tree_node.update(item)
        else:
            if clauses and not occurs_match and "REDEFINES" not in clauses:
                reject(line, "GROUP DESCRIPTION")
                bad = True
            if item.get("redefines"):
                tree_node["redefines"] = item["redefines"]
            if bad:
                offset = None
                tree_node["offset"] = None
            groups.append(tree_node)
    for group in groups:
        group["length"] = offset - group["offset"] if offset is not None and group["offset"] is not None else None
    # Resolve storage from the declaration tree, retaining group-table strides
    # instead of pretending interleaved members are contiguous scalar arrays.
    def measure(node):
        if node["pic"]:
            try:
                unit = parse_pic(node["pic"], node["usage"]).length
            except ValueError:
                return None
            if node["length"] is None:
                return None
        else:
            if node["offset"] is None:
                return None
            sizes = [measure(child) for child in node["children"] if not child.get("redefines")]
            if any(size is None for size in sizes):
                return None
            unit = sum(sizes)
        length = unit * node["occurs"]
        if length > 16 * 1024 * 1024:
            reject(node["line"], "LAYOUT SIZE", reason="Record storage exceeds 16 MiB.")
            return None
        return length

    def byte_overlay(target, node):
        """Narrow group overlay: PIC X DISPLAY members flat over an unsigned integer BINARY item."""
        members = node["children"]
        return bool(target["usage"] == "BINARY" and not target.get("signed") and not target.get("scale")
                    and node["occurs"] == 1 and members
                    and all(m["pic"] and m["usage"] == "DISPLAY" and m["occurs"] == 1 and not m["children"]
                            and not m.get("redefines") and parse_pic(m["pic"], "DISPLAY").category == "X"
                            for m in members))

    def layout(nodes, start=0, dimensions=()):
        position, siblings = start, {}
        for node in nodes:
            length = measure(node)
            alias = node.get("redefines")
            base = position
            if alias:
                target = siblings.get(alias)
                group = target is not None and node["pic"] is None
                if (target is None or target["pic"] is None or
                        (node["pic"] is None and not byte_overlay(target, node)) or
                        target["length"] != length or length is None):
                    reject(node["line"], "GROUP REDEFINES" if node["pic"] is None else "REDEFINES LAYOUT",
                           reason="Overlay must match an earlier elementary sibling's exact span; "
                                  "a group may only overlay an unsigned BINARY item with PIC X members.")
                    base, length = None, None
                else:
                    base = target["offset"]
                    if group:
                        for definition in report["data"]:
                            if definition["name"] == alias:
                                definition["overlay_bytes"] = True
            node["offset"], node["length"] = base, length
            node["dimensions"] = [dict(dimension) for dimension in dimensions]
            if node["children"]:
                unit = length // node["occurs"] if length is not None else None
                child_dimensions = dimensions
                if node["occurs"] != 1:
                    child_dimensions = (*dimensions, {"count": node["occurs"], "stride": unit})
                layout(node["children"], base, child_dimensions)
            if not alias:
                position = position + length if position is not None and length is not None else None
            elif length is None:
                position = None
            siblings[node["name"]] = node
            if node["pic"]:
                definition = next(d for d in report["data"] if d["line"] == node["line"])
                definition.update({key: node[key] for key in ("offset", "length", "dimensions")})
        return position

    layout(report["data_tree"])
    def overlay_group_names(nodes):
        names = set()
        for node in nodes:
            if node.get("redefines") and node["pic"] is None:
                names.add(node["name"])
            names |= overlay_group_names(node.get("children", []))
        return names
    # Only the PIC X members of a byte overlay are addressable; the group itself is not.
    overlay_groups = overlay_group_names(report["data_tree"])
    report["layout_complete"] = all(d["offset"] is not None and d["length"] is not None for d in report["data"])
    definitions = {d["name"]: d for d in report["data"]}
    data_names = set(definitions)
    def descendants(nodes):
        result = set()
        for node in nodes:
            result.add(node["name"])
            result |= descendants(node.get("children", []))
        return result

    all_names = descendants(report["data_tree"]) | {c["name"] for c in report["conditions"]} | {"RETURN-CODE"}
    storage_aliases = {}

    def collect_aliases(nodes):
        for node in nodes:
            storage_aliases[node["name"]] = descendants([node])
            collect_aliases(node.get("children", []))

    collect_aliases(report["data_tree"])
    for field in report["data"]:
        if field.get("redefines") and field["offset"] is not None:
            original = field["redefines"]
            combined = storage_aliases.get(original, {original}) | {field["name"]}
            for alias in combined:
                storage_aliases[alias] = combined
    for condition in report["conditions"]:
        storage_aliases[condition["name"]] = {condition["name"], condition["parent"]} - {None}

    def storage_refs(refs):
        return set().union(*(storage_aliases.get(ref, {ref}) for ref in refs)) if refs else set()

    file_names = {f["name"] for f in report["files"]}
    scopes = []
    evaluate_subjects = []
    logical = []
    logical_ends = {}
    for line, text in statements:
        first = _TOKEN.findall(text)
        first = first[0].upper() if first else ""
        operand_continuation = (
            line > procedure_line and first not in _VERBS | _UNSUPPORTED_VERBS and
            not re.fullmatch(rf"{_PARA}\.", _mask(text)) and
            not re.match(r"(?:NOT\s+)?(?:ON\s+(?:SIZE ERROR|OVERFLOW)|AT END)\b", _mask(text)) and
            logical and not logical[-1][1].rstrip().endswith(".") and
            (re.match(r"(?:STRING|UNSTRING|COMPUTE|ADD|SUBTRACT|MULTIPLY|DIVIDE)\b", logical[-1][1], re.I) or
             (first in {"AND", "OR"} and re.match(r"(?:IF|EVALUATE|WHEN|PERFORM)\b", logical[-1][1], re.I))))
        if operand_continuation:
            origin, prior = logical[-1]
            logical[-1] = origin, prior + " " + text
            logical_ends[origin] = line
            if lines[line - 1][6] != " ":
                reject(line, "CONTINUATION", reason="Indicator continuations are not reconstructed.")
        else:
            logical.append((line, text))
            logical_ends[line] = line

    current = None
    procedure_text = next(text for i, text in statements if i == procedure_line)
    if not re.fullmatch(r"PROCEDURE\s+DIVISION\.", procedure_text, re.I):
        reject(procedure_line, "PROCEDURE DIVISION CLAUSE")
    for line, text in logical:
        if line <= procedure_line:
            if len(lines[line - 1]) > 6 and lines[line - 1][6] not in " ":
                reject(line, "CONTINUATION" if lines[line - 1][6] == "-" else "SOURCE INDICATOR")
            continue
        upper = _mask(text)
        if lines[line - 1][6] != " ":
            reject(line, "CONTINUATION" if lines[line - 1][6] == "-" else "SOURCE INDICATOR",
                   current["name"] if current else None)
        paragraph_match = re.fullmatch(rf"({_PARA})\.", upper)
        if paragraph_match and paragraph_match[1] not in _VERBS | _UNSUPPORTED_VERBS:
            current = {"name": paragraph_match[1], "line": line, "start": line,
                       "end": len(lines), "source": "", "reads": [], "writes": []}
            if report["paragraphs"]:
                report["paragraphs"][-1]["end"] = line - 1
            report["paragraphs"].append(current)
            scopes.clear()
            continue
        if current is None:
            current = {"name": "__MAIN__", "line": line, "start": line, "end": len(lines),
                       "source": "", "reads": [], "writes": []}
            report["paragraphs"].append(current)
        name = current["name"]
        if re.fullmatch(rf"{_NAME}\s+SECTION\.", upper):
            reject(line, "PROCEDURE SECTION", name)
            continue
        tokens = _TOKEN.findall(text)
        if re.sub(_TOKEN, "", text).strip():
            reject(line, "LEXICAL SYNTAX", name)
        verb = tokens[0].upper() if tokens else "EMPTY"
        # Split multiple statements on a physical line, retaining quoted operands.
        starts = [i for i, token in enumerate(tokens)
                  if token.upper() in _VERBS | _UNSUPPORTED_VERBS and not token.startswith(("'", '"'))]
        if not starts or starts[0] != 0:
            starts.insert(0, 0)
        # ON SIZE ERROR, AT END, and NOT AT END can precede a nested statement.
        clause = re.match(r"^(?:ON SIZE ERROR|NOT ON SIZE ERROR|AT END|NOT AT END|ON OVERFLOW|NOT ON OVERFLOW)\b", upper)
        if clause:
            starts = [i for i in starts if i > 0]
            hazard("SIZE_ERROR" if "SIZE ERROR" in clause[0] else "STRING" if "OVERFLOW" in clause[0] else "FILE_STATUS",
                   line, name, "Explicit error/end-of-file branch requires parity checks.")
        starts.append(len(tokens))
        for begin, end in zip(starts, starts[1:]):
            segment = tokens[begin:end]
            if not segment:
                continue
            verb = segment[0].upper()
            body = " ".join(segment).rstrip(" .")
            masked = _mask(body)
            identifiers = set(re.findall(rf"(?<![A-Z0-9-]){_PARA}", masked))
            refs = identifiers & all_names
            reads, writes = set(refs), set()
            if identifiers & overlay_groups:
                reject(line, "GROUP OVERLAY REFERENCE", name,
                       reason="Address the PIC X members of a BINARY overlay, not the overlay group.")
            if verb not in _VERBS:
                reject(line, verb, name)
            elif (identifiers & {"CORRESPONDING", "CORR", "FUNCTION", "OF", "REMAINDER", "MODE"} or
                  (verb != "UNSTRING" and "IN" in identifiers) or
                  (verb not in {"STRING", "UNSTRING", "WHEN"} and identifiers & {"THRU", "THROUGH", "DELIMITED", "POINTER"})):
                variant = sorted(identifiers & {"CORRESPONDING", "CORR", "FUNCTION", "OF", "IN", "THRU", "THROUGH", "REMAINDER", "MODE", "DELIMITED", "POINTER"})[0]
                reject(line, f"{verb} {variant}", name)
            else:
                _validate_statement(body, verb, all_names, line, name, reject)
            for subject in re.findall(rf"(?<![A-Z0-9-])({_NAME})(?:\s*\([^)]*\))?\s+(?:NOT\s+)?NUMERIC\b", masked):
                # A group is alphanumeric when every elementary member is a plain PIC X item.
                members = [definitions[n] for n in _group_members(report["data_tree"], subject) if n in definitions]
                leaves = [m for m in members if m["pic"]]
                if (not leaves or any(m["usage"] != "DISPLAY" or m["occurs"] > 1 or
                                      parse_pic(m["pic"], "DISPLAY").category != "X" for m in leaves)
                        or any(m["occurs"] > 1 or m.get("redefines") for m in members)):
                    reject(line, "CLASS CONDITION", name,
                           "NUMERIC class test is supported only on a PIC X item or a group of PIC X items.")
            for subject, start, size in re.findall(rf"(?<![A-Z0-9-])({_NAME})\s*\(\s*(\d+)\s*:\s*(\d+)\s*\)", masked):
                node = _find_node(report["data_tree"], subject)
                members = [definitions[n] for n in _group_members(report["data_tree"], subject) if n in definitions]
                leaves = [m for m in members if m["pic"]]
                start, size = int(start), int(size)
                if node is None or not leaves:
                    reject(line, "REFERENCE MODIFICATION", name, f"{subject} has no known storage.")
                elif any(m["usage"] != "DISPLAY" or m["signed"] or m["occurs"] > 1 for m in leaves):
                    reject(line, "REFERENCE MODIFICATION", name,
                           f"{subject} must be unsigned, non-table DISPLAY storage.")
                elif (start < 1 or size < 1 or
                      start + size - 1 > sum(parse_pic(m["pic"], "DISPLAY").length for m in leaves)):
                    width = sum(parse_pic(m["pic"], "DISPLAY").length for m in leaves)
                    reject(line, "REFERENCE MODIFICATION", name,
                           f"{subject}({start}:{size}) is outside its {width}-byte length.")
            if verb == "EVALUATE":
                evaluate_subjects.append(len(re.split(r"\bALSO\b", masked)))
            elif verb == "WHEN":
                if not evaluate_subjects:
                    reject(line, "UNMATCHED WHEN", name)
                elif masked != "WHEN OTHER" and len(re.split(r"\bALSO\b", masked)) != evaluate_subjects[-1]:
                    reject(line, "WHEN ARITY", name, "WHEN choices must match EVALUATE subjects.")
            elif verb == "END-EVALUATE" and evaluate_subjects:
                evaluate_subjects.pop()
            if verb == "IF" or verb in {"COMPUTE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE", "READ", "EVALUATE", "STRING", "UNSTRING"} or (
                    verb == "PERFORM" and re.search(r"\b(?:UNTIL|VARYING|TIMES)\b", masked)):
                scopes.append(verb)
            elif verb.startswith("END-"):
                target = verb[4:]
                if target not in scopes:
                    reject(line, f"UNMATCHED {verb}", name)
                else:
                    scopes = scopes[:len(scopes) - 1 - scopes[::-1].index(target)]
            elif verb == "ELSE" and "IF" not in scopes:
                reject(line, "UNMATCHED ELSE", name)
            # Identifiers must resolve; accepting an arbitrary operand spelling
            # would silently bless typos or unsupported clauses as field names.
            keywords = (_VERBS | _UNSUPPORTED_VERBS |
                        {"TO", "FROM", "BY", "INTO", "GIVING", "ROUNDED", "ON", "SIZE", "ERROR",
                         "NOT", "AT", "END", "IS", "EQUAL", "GREATER", "LESS", "THAN", "TIMES",
                         "UNTIL", "VARYING", "INPUT", "OUTPUT", "EXTEND", "RUN", "TRUE", "FALSE",
                         "ZERO", "ZEROS", "ZEROES", "SPACE", "SPACES", "HIGH-VALUES", "LOW-VALUES", "NUMERIC"})
            keywords |= {"ALSO", "OTHER", "ANY", "THRU", "THROUGH", "DELIMITED", "ALL",
                         "WITH", "POINTER", "OVERFLOW", "DELIMITER", "COUNT", "TALLYING", "IN",
                         "AND", "OR"}
            unresolved = identifiers - all_names - file_names - keywords
            if verb == "PERFORM" and len(segment) > 1:
                unresolved.discard(segment[1].upper())
            if unresolved and verb in _VERBS:
                reject(line, "UNRESOLVED DATA NAME", name,
                       "Unrecognised operands: " + ", ".join(sorted(unresolved)))
            if verb == "MOVE":
                parts = re.split(r"\bTO\b", masked, maxsplit=1)
                if len(parts) == 2:
                    reads = set(re.findall(_NAME, parts[0])) & all_names
                    writes = set(re.findall(_NAME, parts[1])) & all_names
                    for dest in writes & data_names:
                        for src in reads & data_names:
                            a, b = definitions[src], definitions[dest]
                            if (a.get("length") or 0) > (b.get("length") or 0) or a.get("digits", 0) > b.get("digits", 0) or a.get("scale", 0) > b.get("scale", 0):
                                hazard("TRUNC", line, name, f"MOVE {src} to {dest} may discard characters or digits.")
                            if a.get("signed") != b.get("signed") and a.get("digits") and b.get("digits"):
                                hazard("SIGN", line, name, f"MOVE mixes signs: {src} to {dest}.")
                        literal = re.match(r"MOVE\s+([+-]?\d+(?:\.\d+)?)\s+TO\b", body, re.I)
                        text_literal = re.match(r"""MOVE\s+('(?:[^']|'')*'|"(?:[^"]|"")*")\s+TO\b""", body, re.I)
                        field = definitions[dest]
                        if literal and field.get("digits"):
                            number = Decimal(literal[1]).copy_abs()
                            # adjusted() is context independent and handles zero.
                            integer_digits = max(0, number.adjusted() + 1) if number else 0
                            scale = max(0, -number.as_tuple().exponent)
                            if integer_digits > field["digits"] - field["scale"] or scale > field["scale"]:
                                hazard("TRUNC", line, name, f"Literal MOVE to {dest} can lose digits.")
                        if text_literal and field.get("length"):
                            quote = text_literal[1][0]
                            width = len(text_literal[1][1:-1].replace(quote * 2, quote))
                            if width > field["length"]:
                                hazard("TRUNC", line, name, f"Literal MOVE to {dest} loses characters.")
            elif verb == "COMPUTE":
                parts = masked.split("=", 1)
                writes = set(re.findall(_NAME, parts[0])) & all_names
                reads = set(re.findall(_NAME, parts[1])) & all_names if len(parts) == 2 else set()
            elif verb in {"ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"}:
                dest = re.split(r"\b(?:GIVING|TO|FROM|BY|INTO)\b", masked)
                writes = set(re.findall(_NAME, dest[-1])) & all_names if len(dest) > 1 else set()
                if "GIVING" in masked:
                    reads -= writes
            elif verb == "INITIALIZE":
                writes, reads = refs, set()
            elif verb in {"STRING", "UNSTRING"}:
                portions = re.split(r"\bINTO\b", masked, maxsplit=1)
                if len(portions) == 2:
                    reads = set(re.findall(_NAME, portions[0])) & all_names
                    receiver_text = re.split(r"\b(?:WITH|ON|NOT ON)\b", portions[1], maxsplit=1)[0]
                    writes = set(re.findall(_NAME, receiver_text)) & all_names
                    pointer = re.search(rf"\bPOINTER\s+({_NAME})", masked)
                    if pointer:
                        writes.add(pointer[1])
                        reads.add(pointer[1])
                    tally = re.search(rf"\bTALLYING\s+IN\s+({_NAME})", masked)
                    if tally:
                        writes.add(tally[1])
                        reads.add(tally[1])
                    # STRING retains the receiver beyond the bytes it replaces.
                    if verb == "STRING":
                        reads |= writes
            elif verb == "READ":
                file = next((f for f in report["files"] if len(segment) > 1 and f["name"] == segment[1].upper()), None)
                if file is None or file["record"] is None:
                    reject(line, "READ RECORD ASSOCIATION", name,
                           "Record write set requires a resolved SELECT/FD association.")
                else:
                    def subtree(nodes, target):
                        for node in nodes:
                            if node["name"] == target:
                                return descendants([node])
                            found = subtree(node.get("children", []), target)
                            if found:
                                return found
                        return set()
                    writes |= {file["record"]} | subtree(report["data_tree"], file["record"])
                    # READ ... INTO moves the record to the target only on a successful read.
                    into = re.search(rf"\bINTO\s+({_NAME})", masked)
                    if into and into[1] in data_names:
                        writes |= {into[1]} | subtree(report["data_tree"], into[1])
                reads = set()
            if verb in {"READ", "WRITE", "OPEN", "CLOSE"}:
                for file in report["files"]:
                    if file["name"] in identifiers and file["status"]:
                        writes.add(file["status"])
            if verb in {"COMPUTE", "ADD", "SUBTRACT", "MULTIPLY", "DIVIDE"}:
                hazard("SIZE_ERROR", line, name, "Arithmetic may overflow; preserve receiver on ON SIZE ERROR.")
                hazard("TRUNC", line, name, "Arithmetic assignment may discard high-order digits or fractional precision.")
            if "ROUNDED" in identifiers or verb in {"COMPUTE", "MULTIPLY", "DIVIDE"}:
                hazard("ROUNDED", line, name, "Explicit rounding or implicit decimal truncation differs from Python arithmetic.")
            if verb in {"STRING", "UNSTRING", "INSPECT"} or re.search(r"\([^)]*:", masked):
                hazard("STRING", line, name, "String padding, truncation or reference modification.")
            if verb in {"READ", "WRITE", "OPEN", "CLOSE"} or re.search(r"\b(?:AT END|INVALID KEY)\b", masked):
                hazard("FILE_STATUS", line, name, "Sequential I/O status and end-of-file/error paths require checks.")
            for ref in refs & data_names:
                field = definitions[ref]
                if field["usage"] == "COMP-3":
                    hazard("PACKED", line, name, f"{ref} uses packed decimal.")
                if field.get("signed"):
                    hazard("SIGN", line, name, f"{ref} is signed.")
                if field.get("digits") == 8 or re.search(r"DATE|YYYY|YYMM|MMDD", ref):
                    hazard("DATE", line, name, f"{ref} is date-like.")
                if field.get("redefines") or any(d.get("redefines") == ref for d in report["data"]):
                    hazard("REDEFINES", line, name, f"{ref} shares storage with an explicit overlay.")
            if verb == "PERFORM" and len(segment) > 1:
                callee = segment[1].upper()
                if re.fullmatch(_PARA, callee) and callee not in {"UNTIL", "VARYING", "WITH", "TEST"}:
                    report["calls"].append({"from": name, "to": callee, "line": line})
            reads, writes = storage_refs(reads), storage_refs(writes)
            current["reads"] = sorted(set(current["reads"]) | reads)
            current["writes"] = sorted(set(current["writes"]) | writes)
            report["ast"].append({"verb": verb, "line": line, "line_end": logical_ends[line],
                                  "paragraph": name, "source": body,
                                  "reads": sorted(reads), "writes": sorted(writes)})
        if tokens and tokens[-1] == ".":
            scopes.clear()
            evaluate_subjects.clear()
    paragraph_names = {p["name"] for p in report["paragraphs"]}
    for call in report["calls"]:
        if call["to"] not in paragraph_names:
            reject(call["line"], "UNRESOLVED PERFORM", call["from"], f"Unknown paragraph {call['to']}.")
    report["input_layouts"] = {}
    for file in report["files"]:
        modes = set()
        for node in report["ast"]:
            if node["verb"] == "OPEN":
                mode = None
                for token in _TOKEN.findall(node["source"]):
                    token = token.upper()
                    if token in {"INPUT", "OUTPUT", "EXTEND"}:
                        mode = token
                    elif token == file["name"] and mode:
                        modes.add(mode)
        file["modes"] = sorted(modes)
        root = next((node for node in report["data_tree"] if node["name"] == file["record"]), None)
        file["layout"], file["record_length"] = [], root["length"] if root else None
        if root and root["offset"] is not None:
            members = descendants([root])
            for field in report["data"]:
                if field["name"] in members and field["offset"] is not None:
                    file["layout"].append(dict(field, offset=field["offset"] - root["offset"]))
            filename = file["assign"]
            if len(filename) >= 2 and filename[0] in "'\"" and filename[-1] == filename[0]:
                filename = filename[1:-1].replace(filename[0] * 2, filename[0])
                if not modes or "INPUT" in modes:
                    report["input_layouts"][filename] = file["layout"]
    for index, paragraph in enumerate(report["paragraphs"]):
        paragraph["source"] = "\n".join(lines[paragraph["start"] - 1:paragraph["end"]]) + "\n"
        paragraph["unsupported"] = [u for u in unsupported if u["paragraph"] in {None, paragraph["name"]}]
        paragraph["supported"] = not paragraph["unsupported"]
        if index + 1 < len(report["paragraphs"]):
            nodes = [n for n in report["ast"] if n["paragraph"] == paragraph["name"]]
            # Conservative: conditional exits do not prove fall-through impossible.
            if not nodes or nodes[-1]["verb"] not in {"STOP", "GOBACK"} or any(n["verb"] == "IF" for n in nodes):
                report["fallthrough"].append({"from": paragraph["name"],
                                              "to": report["paragraphs"][index + 1]["name"],
                                              "line": paragraph["end"]})
    return report


def _find_node(tree, target):
    for node in tree:
        if node["name"] == target:
            return node
        found = _find_node(node.get("children", []), target)
        if found:
            return found
    return None


def _group_members(tree, target):
    """Names of target and everything below it, or an empty set when target is unknown."""
    for node in tree:
        if node["name"] == target:
            stack, names = [node], set()
            while stack:
                item = stack.pop()
                names.add(item["name"])
                stack.extend(item.get("children", []))
            return names
        found = _group_members(node.get("children", []), target)
        if found:
            return found
    return set()


def _validate_statement(body, verb, names, line, paragraph, reject):
    """Recognise a deliberately small grammar rather than a verb allowlist."""
    text = " ".join(_QUOTED.sub(" LITERAL ", body.upper()).split())
    identifier = (rf"{_NAME}(?:\s*\(\s*(?:{_NAME}|\d+)(?:\s*,\s*(?:{_NAME}|\d+))*\s*\))?"
                  r"(?:\s*\(\s*\d+\s*:\s*\d+\s*\))?")
    atom = rf"(?!(?:AND|OR|NOT|ALSO|WHEN|THRU|THROUGH)(?:\s|$))(?:{identifier}|[+-]?\d+(?:\.\d+)?|LITERAL)"
    expression = rf"{atom}(?:\s*(?:[+*/-]|\*\*)\s*{atom})*"
    comparison = r"(?:IS\s+)?(?:NOT\s+)?(?:=|<>|<=|>=|<|>|EQUAL(?:\s+TO)?|GREATER\s+THAN|LESS\s+THAN)"
    class_test = rf"{identifier}\s+(?:NOT\s+)?NUMERIC"
    simple_condition = rf"(?:{class_test}|(?:NOT\s+)?{atom}(?:\s+{comparison}\s+{atom})?)"
    condition = rf"{simple_condition}(?:\s+(?:AND|OR)\s+(?:{simple_condition}|{comparison}\s+{atom}))*"
    choice = rf"(?:OTHER|ANY|{condition}(?:\s+(?:THRU|THROUGH)\s+{atom})?)"
    overflow = r"(?:\s+(?:NOT\s+)?ON OVERFLOW)?"
    sending = rf"{atom}(?:\s+{atom})*\s+DELIMITED\s+BY\s+(?:SIZE|{atom})"
    receiving = rf"{identifier}(?:\s+DELIMITER\s+IN\s+{identifier})?(?:\s+COUNT\s+IN\s+{identifier})?"
    patterns = {
        "MOVE": rf"MOVE\s+{atom}\s+TO\s+{identifier}(?:\s+{identifier})*",
        "COMPUTE": rf"COMPUTE\s+{identifier}(?:\s+ROUNDED)?\s*=\s*{expression}(?:\s+(?:NOT\s+)?ON SIZE ERROR)?",
        "ADD": rf"ADD\s+{atom}(?:\s+{atom})*\s+TO\s+{identifier}(?:\s+GIVING\s+{identifier})?(?:\s+ROUNDED)?",
        "SUBTRACT": rf"SUBTRACT\s+{atom}(?:\s+{atom})*\s+FROM\s+{identifier}(?:\s+GIVING\s+{identifier})?(?:\s+ROUNDED)?",
        "MULTIPLY": rf"MULTIPLY\s+{atom}\s+BY\s+{identifier}(?:\s+GIVING\s+{identifier})?(?:\s+ROUNDED)?",
        "DIVIDE": rf"DIVIDE\s+{atom}\s+(?:INTO|BY)\s+{atom}(?:\s+GIVING\s+{identifier})?(?:\s+ROUNDED)?",
        "IF": rf"IF\s+{condition}",
        "EVALUATE": rf"EVALUATE\s+{condition}(?:\s+ALSO\s+{condition})*",
        "WHEN": rf"WHEN\s+{choice}(?:\s+ALSO\s+{choice})*",
        "STRING": rf"STRING\s+{sending}(?:\s+{sending})*\s+INTO\s+{identifier}(?:\s+WITH\s+POINTER\s+{identifier})?{overflow}",
        "UNSTRING": rf"UNSTRING\s+{atom}\s+DELIMITED\s+BY\s+(?:ALL\s+)?{atom}"
                    rf"(?:\s+OR\s+(?:ALL\s+)?{atom})*\s+INTO\s+{receiving}(?:\s+{receiving})*"
                    rf"(?:\s+WITH\s+POINTER\s+{identifier})?(?:\s+TALLYING\s+IN\s+{identifier})?{overflow}",
        "PERFORM": rf"PERFORM\s+(?:(?:{identifier}|{_PARA})(?:\s+(?:{atom}\s+TIMES|UNTIL\s+{condition}))?|{atom}\s+TIMES|UNTIL\s+{condition}|VARYING\s+{identifier}\s+FROM\s+{atom}\s+BY\s+{atom}\s+UNTIL\s+{condition})",
        "DISPLAY": rf"DISPLAY\s+{atom}(?:\s+{atom})*",
        "INITIALIZE": rf"INITIALIZE\s+{identifier}(?:\s+{identifier})*",
        "READ": rf"READ\s+{identifier}(?:\s+INTO\s+{identifier})?(?:\s+(?:NOT\s+)?AT END)?",
        "WRITE": rf"WRITE\s+{identifier}(?:\s+FROM\s+{identifier})?",
        "OPEN": rf"OPEN(?:\s+(?:INPUT|OUTPUT|EXTEND)\s+{identifier}(?:\s+{identifier})*)+",
        "CLOSE": rf"CLOSE\s+{identifier}(?:\s+{identifier})*",
        "STOP": "STOP RUN",
    }
    if verb in patterns:
        if not re.fullmatch(patterns[verb], text):
            reject(line, f"{verb} SYNTAX", paragraph, "Outside the validated statement grammar.")
    elif text != verb:
        reject(line, f"{verb} SYNTAX", paragraph, "Unexpected operands on control delimiter.")
