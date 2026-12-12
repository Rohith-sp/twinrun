"""COBOL-side coverage and data-flow attribution, computed from the oracle.

Coverage is measured on the original COBOL program (GnuCOBOL -ftraceall), not on
the translation: a translation that silently drops a branch cannot make its own
coverage look complete. Attribution names the paragraphs that could have
produced a differing output field; it lists suspects, it does not prove a cause.
"""

import os

# Verbs GnuCOBOL does not emit as separately traced statements.
_NOT_TRACED = {"ELSE", "WHEN", "CONTINUE"}


def _origin(analysis: dict, line: int, main_file: str) -> str:
    mapping = analysis.get("source_map") or []
    origin = mapping[line - 1] if 0 < line <= len(mapping) else {"file": "<source>", "line": line}
    name = main_file if origin.get("file") == "<source>" else os.path.basename(str(origin.get("file")))
    return f"{name}:{origin.get('line')}"


def executable_statements(analysis: dict) -> list[dict]:
    return [statement for statement in analysis.get("ast", [])
            if not statement["verb"].startswith("END-") and statement["verb"] not in _NOT_TRACED]


def merge_hits(*traces) -> dict:
    hits = {}
    for trace in traces:
        for key, count in ((trace or {}).get("hits") or {}).items():
            hits[key] = hits.get(key, 0) + count
    return hits


def cobol_coverage(analysis: dict, hits: dict, main_file: str = "module.cbl") -> dict:
    """Statement coverage of the COBOL oracle, overall and per paragraph."""
    paragraphs = {p["name"]: {"total": 0, "covered": 0, "uncovered": [],
                              "reached": hits.get(_origin(analysis, p["line"], main_file), 0) > 0}
                  for p in analysis.get("paragraphs", [])}
    total = covered = 0
    for statement in executable_statements(analysis):
        entry = paragraphs.get(statement.get("paragraph"))
        if entry is None:
            continue
        key = _origin(analysis, statement["line"], main_file)
        executed = hits.get(key, 0) > 0
        entry["total"] += 1
        total += 1
        if executed:
            entry["covered"] += 1
            entry["reached"] = True
            covered += 1
        else:
            entry["uncovered"].append({"line": statement["line"], "source_line": key,
                                       "verb": statement["verb"], "source": statement.get("source", "")})
    for entry in paragraphs.values():
        entry["ratio"] = entry["covered"] / entry["total"] if entry["total"] else (1.0 if entry["reached"] else 0.0)
    return {"measured_on": "COBOL oracle (GnuCOBOL -ftraceall statement trace)",
            "total": total, "covered": covered, "ratio": covered / total if total else None,
            "paragraphs": paragraphs}


def differing_fields(comparison: dict) -> tuple[set[str], bool]:
    """Field names that differ, and whether some difference has no field detail."""
    fields, unattributed = set(), False
    for output in comparison.get("outputs", {}).values():
        if output.get("missing"):
            unattributed = True
        for difference in output.get("differences", []):
            names = [item["field"] for item in difference.get("fields", [])]
            if names:
                fields.update(names)
            else:
                unattributed = True
    if comparison.get("oracle_status") != comparison.get("python_status"):
        unattributed = True
    return fields, unattributed


def suspects(analysis: dict, fields: set[str]) -> dict:
    """Paragraphs that write a differing field, directly or through upstream data flow.

    Flow-insensitive backward closure over the analyzer's per-statement data
    reads and writes. Control dependencies are deliberately left out: including
    them implicates nearly every paragraph through shared status flags. The
    result is a list of suspects, not causal attribution.
    """
    statements = analysis.get("ast", [])
    direct = sorted({s["paragraph"] for s in statements if set(s.get("writes", [])) & fields})
    wanted, seen, upstream = set(fields), set(), set()
    while wanted - seen:
        current = wanted - seen
        seen |= current
        for statement in statements:
            if set(statement.get("writes", [])) & current:
                upstream.add(statement["paragraph"])
                wanted.update(statement.get("reads", []))
    return {"fields": sorted(fields), "direct": direct, "upstream": sorted(upstream - set(direct))}
