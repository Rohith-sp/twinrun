"""Layout-validated generation with a deterministic boundary-value fallback."""

import json
import random
import re


def validate_records(contents: str, layout: list[dict], *, line_sequential=True) -> list[str]:
    from twinrun.runtime import RecordCodec
    width = max(item["offset"] + item["length"] for item in layout)
    data = contents.encode("latin1")
    if line_sequential:
        chunks = data.split(b"\n")
        if chunks and chunks[-1] == b"":
            chunks.pop()
        records = [chunk.removesuffix(b"\r").decode("latin1") for chunk in chunks]
    else:
        if len(data) % width:
            raise ValueError("partial fixed sequential record")
        records = [data[start:start+width].decode("latin1") for start in range(0, len(data), width)]
    for number, record in enumerate(records, 1):
        raw = record.encode("latin1")
        if len(raw) != width:
            raise ValueError(f"record {number}: expected width {width}, got {len(raw)}")
        # Packed and display records need the runtime's codec, not string-to-int guesses.
        codec = RecordCodec(layout)
        try:
            codec.decode(raw)
        except (ValueError, ArithmeticError, UnicodeError) as exc:
            raise ValueError(f"record {number}: invalid field: {exc}") from None
    return records


def line_mode(analysis, name):
    file = next((file for file in analysis.get("files", []) if file["assign"].strip("\"'") == name), None)
    return file is None or file.get("organization") == "LINE SEQUENTIAL"


def augment_inputs(inputs: dict[str, str], analysis: dict, propose=None, *, seed=42, ledger=None):
    result = dict(inputs)
    layouts = analysis.get("input_layouts", {})
    for name, contents in inputs.items():
        layout = layouts.get(name)
        if not layout:
            if ledger:
                ledger.record("gen_inputs", unit=name, status="skipped", error="No resolved input layout; seed preserved without validation claim")
            continue
        line_sequential = line_mode(analysis, name)
        records = validate_records(contents, layout, line_sequential=line_sequential)
        proposed = []
        if propose:
            response = propose(
                "Generate fixed-width COBOL input records exercising these hazards. Return JSON records: array of strings.\n"
                + json.dumps({"layout": layout, "hazards": analysis["hazards"], "seeds": records, "seed": seed}),
                schema={"type": "object", "required": ["records"], "properties": {
                    "records": {"type": "array", "items": {"type": "string"}, "maxItems": 200}}},
                stage="gen_inputs", unit=name)
            proposed = response["records"]
        elif records:
            # Only mutate plain unsigned display fields; never invent packed/sign encodings.
            for digit in ("0", "9"):
                candidate = list(records[0])
                for field in layout:
                    if re.fullmatch(r"9(?:\(\d+\))?(?:V9(?:\(\d+\))?)?", field["pic"], re.I) and field.get("usage", "DISPLAY") == "DISPLAY":
                        offset, length = field["offset"], field["length"]
                        candidate[offset:offset+length] = digit * length
                proposed.append("".join(candidate))
            random.Random(seed).shuffle(proposed)
        invalid = 0
        for record in proposed:
            try:
                validated = validate_records(record + ("\n" if line_sequential else ""), layout, line_sequential=line_sequential)
                if len(validated) != 1:
                    raise ValueError("proposal must be exactly one record")
            except (ValueError, UnicodeError):
                invalid += 1
                continue
            if record not in records:
                records.append(record)
        result[name] = ("\n".join(records) + ("\n" if records else "")) if line_sequential else "".join(records)
        if ledger:
            ledger.record("gen_inputs", unit=name, status="ok", invalid_records=invalid, records=len(records))
    return result
