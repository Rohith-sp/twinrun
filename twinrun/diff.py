"""Compare sequential output records without using a model."""

from itertools import zip_longest


def compare_records(expected: bytes, actual: bytes, record_width: int | None = None) -> dict:
    """Compare newline-delimited records, preserving undecodable bytes."""
    def records(data):
        return [data[i:i+record_width] for i in range(0, len(data), record_width)] if record_width else data.splitlines()
    left, right = records(expected), records(actual)
    differences = []
    matched = 0
    for number, (want, got) in enumerate(zip_longest(left, right), 1):
        if want == got:
            matched += 1
            continue
        differences.append({
            "record": number,
            "expected": want.decode("utf-8", "backslashreplace") if want is not None else None,
            "actual": got.decode("utf-8", "backslashreplace") if got is not None else None,
        })
    return {"matched": matched, "total": max(len(left), len(right)), "differences": differences}


def compare_fields(expected: bytes, actual: bytes, layout: list[dict], *, record_width: int | None = None) -> dict:
    """Attach byte-exact field slices to mismatching newline records."""
    result = compare_records(expected, actual, record_width=record_width)
    def records(data):
        return [data[i:i+record_width] for i in range(0, len(data), record_width)] if record_width else data.splitlines()
    left, right = records(expected), records(actual)
    for difference in result["differences"]:
        index = difference["record"] - 1
        fields = []
        for field in layout:
            offset, length = field["offset"], field["length"]
            want = left[index][offset:offset+length] if index < len(left) else None
            got = right[index][offset:offset+length] if index < len(right) else None
            if want != got:
                fields.append({"field": field["name"],
                               "expected": want.decode("latin1") if want is not None else None,
                               "actual": got.decode("latin1") if got is not None else None})
        difference["fields"] = fields
    return result
