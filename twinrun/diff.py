"""Compare sequential output records without using a model."""

from itertools import zip_longest


def compare_records(expected: bytes, actual: bytes) -> dict:
    """Compare newline-delimited records, preserving undecodable bytes."""
    left, right = expected.splitlines(), actual.splitlines()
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
