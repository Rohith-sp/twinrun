"""Deterministic test-input generation from the copybook layout, no model.

The oracle is executable, so divergences need not be predicted: any record on
which COBOL and Python disagree is a defect. Generation therefore aims to
exercise the program broadly, independent of the hazard list:

1. per-field boundary values (zero, one unit, maximum, maximum minus one unit,
   halfway, powers of ten), varied one field at a time from each seed record;
2. literals harvested from the PROCEDURE DIVISION (comparison constants and
   their neighbours, quoted values for short text fields);
3. seeded random combinations of the above plus uniform in-range values.

Every record is encoded by the runtime codec and validated against the layout,
so generation can never produce a record the layout does not describe.
"""

import random
import re
from decimal import Decimal

from twinrun.runtime import RecordCodec, parse_pic

_NUMBER = re.compile(r"(?<![A-Z0-9-])[+-]?\d+(?:\.\d+)?(?![A-Z0-9-])", re.I)
_QUOTED = re.compile(r"""'((?:[^']|'')*)'|"((?:[^"]|"")*)\"""")


def harvest_literals(analysis: dict) -> tuple[set[Decimal], set[str]]:
    numbers, texts = set(), set()
    for statement in analysis.get("ast", []):
        source = statement.get("source", "")
        for match in _QUOTED.finditer(source):
            texts.add(match.group(1) if match.group(1) is not None else match.group(2))
        for match in _NUMBER.finditer(_QUOTED.sub(" ", source)):
            numbers.add(Decimal(match.group()))
    return numbers, texts


def numeric_values(pic, numbers: set[Decimal]) -> list[Decimal]:
    unit = Decimal(1).scaleb(-pic.scale)
    maximum = Decimal(10) ** (pic.digits - pic.scale) - unit
    candidates = {Decimal(0), unit, maximum, maximum - unit, (maximum / 2).quantize(unit)}
    candidates |= {Decimal(10) ** power for power in range(pic.digits - pic.scale)}
    if pic.scale:
        candidates |= {Decimal(5).scaleb(-pic.scale), Decimal(1) - unit}
    for literal in numbers:
        candidates |= {literal - unit, literal, literal + unit}
    values = []
    for value in sorted(candidates):
        if pic.signed:
            values.extend([value, -value] if value else [value])
        elif value >= 0:
            values.append(value)
    return [v for v in values if abs(v) <= maximum and v == v.quantize(unit)]


def text_values(pic, texts: set[str]) -> list[str]:
    length = pic.length
    values = [" " * length, "A" * length, "Z" * length, "9" * length, "a" + " " * (length - 1)]
    values += [text for text in sorted(texts) if 0 < len(text) <= length]
    return values


def field_values(field: dict, literals) -> list:
    pic = parse_pic(field["pic"], field.get("usage", "DISPLAY"))
    numbers, texts = literals
    if pic.category == "numeric":
        return numeric_values(pic, numbers)
    if pic.category in {"X", "A"}:
        return text_values(pic, texts)
    return []


def _random_value(field: dict, rng: random.Random, pool: list):
    pic = parse_pic(field["pic"], field.get("usage", "DISPLAY"))
    if pool and rng.random() < 0.6:
        return rng.choice(pool)
    if pic.category == "numeric":
        value = Decimal(rng.randrange(10 ** pic.digits)).scaleb(-pic.scale)
        return -value if pic.signed and rng.random() < 0.5 else value
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789-"
    return "".join(rng.choice(alphabet) for _ in range(pic.length))


def generate_records(layout: list[dict], seeds: list[str], analysis: dict, *,
                     seed: int = 42, random_records: int = 40, limit: int = 400) -> list[str]:
    """Return new records (seeds excluded), deterministic for a given seed."""
    codec = RecordCodec(layout)
    fields = [f for f in layout if f.get("pic") and not f.get("redefines") and f.get("occurs", 1) == 1]
    literals = harvest_literals(analysis)
    pools = {f["name"]: field_values(f, literals) for f in fields}
    bases = [codec.decode(record.encode("latin1")) for record in seeds] or [{}]
    rng = random.Random(seed)
    proposals = []
    for base in bases[:3]:
        for field in fields:
            for value in pools[field["name"]]:
                proposals.append({**base, field["name"]: value})
    for _ in range(random_records):
        base = rng.choice(bases)
        proposals.append({**base, **{f["name"]: _random_value(f, rng, pools[f["name"]]) for f in fields}})
    seen, records = set(seeds), []
    for values in proposals:
        try:
            record = codec.encode(values).decode("latin1")
            codec.decode(record.encode("latin1"))
        except (ValueError, ArithmeticError, UnicodeError, TypeError, KeyError):
            continue
        if "\n" in record or "\r" in record or record in seen:
            continue
        seen.add(record)
        records.append(record)
    if len(records) > limit:
        # Keep a deterministic, spread-out subset rather than the first N.
        records = sorted(rng.sample(records, limit), key=records.index)
    return records


def split_holdout(records: list[str], every: int = 4) -> tuple[list[str], list[str]]:
    """Deterministic train/held-out split: every n-th generated record is held out."""
    train = [r for i, r in enumerate(records) if i % every != every - 1]
    holdout = [r for i, r in enumerate(records) if i % every == every - 1]
    return train, holdout
