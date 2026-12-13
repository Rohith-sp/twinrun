"""Small, explicitly bounded decimal operations for translated programs."""

from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, localcontext
from fractions import Fraction
from pathlib import Path
import re

__all__ = [
    "Pic", "parse_pic", "assign_decimal", "compute", "move", "add", "subtract",
    "multiply", "divide", "encode_packed", "decode_packed", "RecordCodec", "SequentialFile",
    "string", "unstring", "StringResult", "UnstringResult", "API_REFERENCE", "display", "compare", "is_numeric", "NUMERIC_API_NOTE", "splice", "REFMOD_API_NOTE",
    "BINARY_API_NOTE", "binary_peek", "binary_poke",
]

MAX_NUMERIC_DIGITS = 4096

API_REFERENCE = """cobol_rt public API (bounded helpers, not a COBOL interpreter):
Use Decimal/int/decimal text, never float or Python round(). Numeric bounds:
4096 coefficient digits and absolute exponent; arithmetic can raise ValueError.
parse_pic(picture, usage='DISPLAY') -> Pic(picture,usage,category,digits,scale,signed,length).
assign_decimal(Decimal, digits, scale, *, rounded=False) -> Decimal; overflow raises.
compute(value, target_pic, *, rounded=False, current=None, on_size_error=None) -> Decimal.
Without a handler, overflow keeps low-order digits. With handler, supply current;
overflow invokes callback and returns current unchanged. ROUNDED ties away from zero.
add(a,b), subtract(a,b), multiply(a,b) -> exact Decimal.
compare(a,b) -> -1/0/1; numeric pairs compare numerically, text pads with spaces.
divide(a,b,target=None,*,rounded=False) -> Decimal; repeating division needs target.
move(value,target_pic,*,source_pic=None) -> Decimal for numeric, str for text/edited.
Text is padded/truncated. Numeric-to-X requires source_pic; sign is not emitted.
Only fixed leading-plus edited pictures (+999.99 and repetitions) are supported.
display(value,pic) -> str for COBOL DISPLAY/stdout, NOT record encoding: 9V99
value .13 displays '0.13' but encodes as record bytes b'013'. Numeric DISPLAY
zero-fills all declared digits, emits a decimal point for V and a leading
explicit +/- for signed numeric PIC (including COMP-3). Text is MOVE-padded/
truncated; fixed edited PIC uses move(). No newline is added by the helper.
encode_packed(value,pic), decode_packed(bytes,pic); string PIC means COMP-3.
RecordCodec(layout).encode(values)->bytes; .decode(bytes)->dict; .length is width.
Layout fields: name,pic,usage,offset,length,occurs; offsets must be record-relative.
Equal-span elementary redefines overlays use shared bytes; encode accepts either
view and rejects conflicting supplied views. Group-table dimensions are not codecs.
STRING: string(parts, current, *, delimiters=None, pointer=1, on_overflow=None)
-> StringResult(value,pointer,overflow). None delimiter means SIZE; str delimiter
ends that sending item. Receiver suffix is preserved. Pointer is 1-based.
UNSTRING: unstring(source, targets, *, delimiter=' ', all_delimiter=False, pointer=1,
current=None,on_overflow=None) -> UnstringResult(values,counts,delimiters,pointer,tally,overflow).
targets are X/A pictures; current retains unfilled receivers. Single delimiter only.
SequentialFile(path,record_length,mode='INPUT',*,line_sequential=False):
context manager; read()->bytes|None, write(bytes), status, open(),close().
Modes INPUT/OUTPUT/EXTEND. Binary mode has exact fixed width and no separators.
Line mode pads short input, accepts LF/CRLF and final unterminated line,
trims trailing spaces on write and emits LF; printable ASCII only. Overlong
lines raise ValueError/status 04 (no silent truncation/splitting).
Statuses: 00 success,10 EOF,04 bad input width,09 invalid line bytes,35 missing,
41 already open,42 not open,44 output width,47/48 wrong mode,30 OS failure.
Signed DISPLAY overpunch, group table codecs, general editing, binary usage,
full dialect sign/rounding modes are not implemented. See docs/cobol_rt_limits.md.
"""


def _bounded_decimal(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("numeric value must be finite")
    parts = value.as_tuple()
    if (len(parts.digits) > MAX_NUMERIC_DIGITS or abs(parts.exponent) > MAX_NUMERIC_DIGITS or
            abs(value.adjusted()) > MAX_NUMERIC_DIGITS):
        raise ValueError("numeric value exceeds 4096-digit/exponent bound")
    return value


def assign_decimal(value: Decimal, digits: int, scale: int, *, rounded: bool = False) -> Decimal:
    """Assign to a signed decimal field, raising rather than hiding size errors."""
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("value must be a finite Decimal")
    _bounded_decimal(value)
    if digits <= 0 or digits > MAX_NUMERIC_DIGITS or scale < 0 or scale > digits:
        raise ValueError("invalid field precision")
    with localcontext() as ctx:
        ctx.prec = max(digits + 2, len(value.as_tuple().digits) + abs(value.adjusted()) + scale + 2)
        result = value.quantize(Decimal(1).scaleb(-scale), rounding=ROUND_HALF_UP if rounded else ROUND_DOWN)
        if abs(result) >= Decimal(10) ** (digits - scale):
            raise OverflowError("decimal field size exceeded")
        return result


@dataclass(frozen=True)
class Pic:
    picture: str
    usage: str
    category: str
    digits: int
    scale: int
    signed: bool
    length: int


def parse_pic(picture: str, usage: str = "DISPLAY") -> Pic:
    """Parse unedited 9/S9/V, X and A pictures; reject dialect-dependent forms."""
    picture = picture.upper().strip()
    usage = usage.upper().strip()
    usage = {"PACKED-DECIMAL": "COMP-3", "COMPUTATIONAL-3": "COMP-3",
             "COMP": "BINARY", "COMPUTATIONAL": "BINARY"}.get(usage, usage)
    if usage not in {"DISPLAY", "COMP-3", "BINARY"}:
        raise ValueError(f"unsupported usage: {usage}")
    expanded = ""
    pos = 0
    for match in re.finditer(r"([9SXAV+.])(?:\((\d{1,5})\))?", picture):
        if match.start() != pos:
            raise ValueError(f"unsupported PIC: {picture}")
        count = int(match.group(2) or 1)
        if not 1 <= count <= 4096 or len(expanded) + count > 4096:
            raise ValueError("PIC length must be between 1 and 4096")
        if match.group(1) in "SV+." and match.group(2):
            raise ValueError("S and V cannot be repeated")
        expanded += match.group(1) * count
        pos = match.end()
    if pos != len(picture) or not expanded:
        raise ValueError(f"unsupported PIC: {picture}")
    if re.fullmatch(r"\+9+\.9+", expanded) and usage == "DISPLAY":
        return Pic(picture, usage, "edited", expanded.count("9"), len(expanded.split(".")[1]),
                   True, len(expanded))
    if re.fullmatch(r"X+|A+", expanded):
        if usage != "DISPLAY":
            raise ValueError("packed text is not supported")
        return Pic(picture, usage, expanded[0], 0, 0, False, len(expanded))
    if not re.fullmatch(r"S?9+(?:V9+)?", expanded):
        raise ValueError(f"unsupported PIC: {picture}")
    digits = expanded.count("9")
    scale = len(expanded.split("V")[1]) if "V" in expanded else 0
    if usage == "BINARY":
        if digits > 18:
            raise ValueError("BINARY supports at most 18 digits")
        length = 1 if digits <= 2 else 2 if digits <= 4 else 4 if digits <= 9 else 8
    else:
        length = (digits + 2) // 2 if usage == "COMP-3" else digits
    return Pic(picture, usage, "numeric", digits, scale, expanded.startswith("S"), length)


def _pic(value: Pic | str) -> Pic:
    return parse_pic(value) if isinstance(value, str) else value


def _decimal(value) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, str)):
        raise TypeError("numeric values must be Decimal, int or decimal text, never float")
    if ((isinstance(value, str) and len(value) > MAX_NUMERIC_DIGITS + 32) or
            (isinstance(value, int) and value.bit_length() > 13607)):
        raise ValueError("numeric input exceeds size bound")
    try:
        result = Decimal(value)
    except (ValueError, ArithmeticError) as exc:
        raise ValueError("invalid numeric value") from exc
    return _bounded_decimal(result)


def _fraction_decimal(value: Fraction) -> Decimal:
    """Exact finite decimal construction, independent of the ambient context."""
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 13607:
        raise ValueError("numeric arithmetic exceeds size bound")
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        twos += 1
        denominator //= 2
    while denominator % 5 == 0:
        fives += 1
        denominator //= 5
    if denominator != 1:
        raise ValueError("non-terminating division requires explicit target precision")
    scale = max(twos, fives)
    if scale > MAX_NUMERIC_DIGITS:
        raise ValueError("numeric scale exceeds size bound")
    coefficient = value.numerator * 2 ** (scale - twos) * 5 ** (scale - fives)
    if coefficient.bit_length() > 13607:
        raise ValueError("numeric coefficient exceeds size bound")
    return _bounded_decimal(Decimal((int(coefficient < 0), tuple(map(int, str(abs(coefficient)))), -scale)))


def add(left, right) -> Decimal:
    return _fraction_decimal(Fraction(_decimal(left)) + Fraction(_decimal(right)))


def subtract(left, right) -> Decimal:
    return _fraction_decimal(Fraction(_decimal(left)) - Fraction(_decimal(right)))


def multiply(left, right) -> Decimal:
    return _fraction_decimal(Fraction(_decimal(left)) * Fraction(_decimal(right)))


def compare(left, right) -> int:
    """COBOL-style ordering: numeric pairs numerically, text padded with spaces."""
    numeric = (Decimal, int)
    if isinstance(left, numeric) and not isinstance(left, bool) and isinstance(right, numeric) and not isinstance(right, bool):
        a, b = _decimal(left), _decimal(right)
    else:
        a, b = str(left), str(right)
        width = max(len(a), len(b))
        a, b = a.ljust(width), b.ljust(width)
    return -1 if a < b else (1 if a > b else 0)


NUMERIC_API_NOTE = (
    "is_numeric(text) -> bool: COBOL class test 'X IS NUMERIC' for an unsigned PIC X/9 DISPLAY "
    "field value; True only when text is non-empty and every character is 0-9 "
    "(spaces, signs and decimal points make it False). 'NOT NUMERIC' is `not is_numeric(x)`."
)


def is_numeric(value) -> bool:
    text = value.decode("latin-1") if isinstance(value, bytes) else str(value)
    return bool(text) and all("0" <= ch <= "9" for ch in text)


REFMOD_API_NOTE = (
    "Reference modification NAME(s:l): a read is text[s-1:s-1+l]. A write is "
    "splice(text, s, l, value) -> new text: value is MOVE-padded with spaces or truncated to l "
    "characters and replaces those characters; the rest is unchanged. For a group, text is the "
    "concatenation of its members' DISPLAY text (numeric members zero-filled digits, see display()); "
    "rebuild each member from the spliced text. Bounds are fixed literals checked at analysis time."
)


def splice(text, start: int, size: int, value) -> str:
    text, value = str(text), str(value)
    if start < 1 or size < 1 or start + size - 1 > len(text):
        raise ValueError("reference modification outside field")
    return text[:start - 1] + value[:size].ljust(size) + text[start - 1 + size:]


BINARY_API_NOTE = """Byte overlay of an unsigned BINARY item (a group REDEFINES whose members are PIC X):
binary_peek(value, picture, offset, size) -> str   text of `size` bytes at 0-based `offset` of the
  big-endian storage of `value`. Use it to READ a member of the overlay group.
binary_poke(value, picture, offset, text) -> Decimal   new binary value after writing `text` (exactly
  the member's size, already MOVE-padded) at `offset`. Use it to WRITE a member; assign the result
  back to the binary item. The result is the raw stored value and is not truncated to the PIC digits.
MOVE of a number to the BINARY item truncates to its PIC digits like any numeric field.
Never re-implement byte packing yourself."""


def _binary_field(picture, value) -> tuple[Pic, int]:
    field = picture if isinstance(picture, Pic) else parse_pic(picture, "BINARY")
    if field.usage != "BINARY" or field.category != "numeric" or field.signed or field.scale:
        raise ValueError("byte overlay requires an unsigned integer BINARY picture")
    number = _decimal(value)
    if number != number.to_integral_value() or number < 0:
        raise ValueError("binary value must be a non-negative integer")
    return field, int(number) % (1 << (8 * field.length))


def binary_peek(value, picture, offset: int, size: int) -> str:
    field, number = _binary_field(picture, value)
    if offset < 0 or size < 1 or offset + size > field.length:
        raise ValueError("overlay member outside the binary item")
    data = number.to_bytes(field.length, "big")
    return data[offset:offset + size].decode("latin1")


def binary_poke(value, picture, offset: int, text) -> Decimal:
    field, number = _binary_field(picture, value)
    data = bytearray(number.to_bytes(field.length, "big"))
    raw = str(text).encode("latin1", errors="strict")
    if offset < 0 or not raw or offset + len(raw) > field.length:
        raise ValueError("overlay member outside the binary item")
    data[offset:offset + len(raw)] = raw
    return Decimal(int.from_bytes(data, "big"))


def divide(left, right, target: Pic | str | None = None, *, rounded=False) -> Decimal:
    value = Fraction(_decimal(left)) / Fraction(_decimal(right))
    if target is None:
        return _fraction_decimal(value)
    field = _pic(target)
    scaled = value * 10 ** field.scale
    sign = -1 if scaled < 0 else 1
    quotient, remainder = divmod(abs(scaled.numerator), scaled.denominator)
    if rounded and remainder * 2 >= scaled.denominator:
        quotient += 1
    return compute(_fraction_decimal(Fraction(sign * quotient, 10 ** field.scale)), field)


def compute(value, target: Pic | str, *, rounded=False, current=None, on_size_error=None) -> Decimal:
    """Arithmetic assignment. Overflow truncates unless a size-error handler is supplied."""
    field = _pic(target)
    if field.category != "numeric":
        raise ValueError("COMPUTE requires a numeric PIC")
    numeric = _decimal(value)
    try:
        result = assign_decimal(numeric, field.digits, field.scale, rounded=rounded)
    except OverflowError:
        if on_size_error is not None:
            if current is None:
                raise ValueError("size error handling requires the unchanged current value")
            on_size_error()
            return _decimal(current)
        scaled = Fraction(numeric) * 10 ** field.scale
        sign = -1 if scaled < 0 else 1
        quotient, remainder = divmod(abs(scaled.numerator), scaled.denominator)
        if rounded and remainder * 2 >= scaled.denominator:
            quotient += 1
        result = _fraction_decimal(Fraction(sign * (quotient % 10 ** field.digits),
                                            10 ** field.scale))
    return result if field.signed else result.copy_abs()


def move(value, target: Pic | str, *, source_pic: Pic | str | None = None):
    """Elementary MOVE; numeric receivers align decimals, text receivers align left."""
    field = _pic(target)
    if field.category == "edited":
        numeric = Pic(field.picture, "DISPLAY", "numeric", field.digits, field.scale, True, field.digits)
        number = compute(value, numeric)
        digits = str(int(Fraction(number.copy_abs()) * 10 ** field.scale)).zfill(field.digits)
        return ("-" if number < 0 else "+") + digits[:-field.scale] + "." + digits[-field.scale:]
    if field.category == "numeric":
        if isinstance(value, str) and not re.fullmatch(r"[+-]?\d+(?:\.\d+)?", value.strip()):
            raise ValueError("invalid numeric MOVE text")
        return compute(value, field)
    if not isinstance(value, str):
        if source_pic is None:
            raise ValueError("numeric-to-text MOVE requires source_pic")
        source = _pic(source_pic)
        if source.category != "numeric":
            raise ValueError("source_pic must be numeric")
        number = compute(value, source).copy_abs()
        coefficient = int(Fraction(number) * 10 ** source.scale)
        value = str(coefficient).zfill(source.digits)
    value.encode("ascii")
    result = value[:field.length].ljust(field.length)
    if field.category == "A" and not re.fullmatch(r"[A-Za-z ]*", result):
        raise ValueError("PIC A accepts ASCII letters and spaces only")
    return result


def display(value, pic: Pic | str) -> str:
    """Format stdout DISPLAY, distinct from physical DISPLAY-usage record bytes."""
    field = _pic(pic)
    if field.category != "numeric":
        return move(value, field)
    number = compute(value, field)
    digits = str(int(Fraction(number.copy_abs()) * 10 ** field.scale)).zfill(field.digits)
    if field.scale:
        digits = digits[:-field.scale] + "." + digits[-field.scale:]
    return (("-" if number < 0 else "+") if field.signed else "") + digits


def encode_packed(value, picture: Pic | str) -> bytes:
    field = parse_pic(picture, "COMP-3") if isinstance(picture, str) else picture
    if field.category != "numeric" or field.usage != "COMP-3":
        raise ValueError("packed encoding requires COMP-3")
    number = assign_decimal(_decimal(value), field.digits, field.scale)
    if number < 0 and not field.signed:
        raise ValueError("negative value in unsigned packed field")
    coefficient = int(Fraction(number.copy_abs()) * 10 ** field.scale)
    nibbles = str(coefficient).zfill(field.digits) + ("d" if number < 0 else "c" if field.signed else "f")
    return bytes.fromhex(nibbles.zfill(field.length * 2))


def decode_packed(data: bytes, picture: Pic | str) -> Decimal:
    field = parse_pic(picture, "COMP-3") if isinstance(picture, str) else picture
    if field.category != "numeric" or field.usage != "COMP-3" or len(data) != field.length:
        raise ValueError("invalid packed field width or usage")
    nibbles = data.hex()
    sign = nibbles[-1]
    digits = nibbles[:-1]
    padding = len(digits) - field.digits
    if (sign not in "cdf" or not digits.isdecimal() or
            any(c != "0" for c in digits[:padding]) or (sign == "d" and not field.signed)):
        raise ValueError("invalid packed digits, padding or sign")
    return _fraction_decimal(Fraction((-1 if sign == "d" else 1) * int(digits), 10 ** field.scale))


class RecordCodec:
    """Strict ASCII DISPLAY/COMP-3 elementary, non-overlapping record layout."""

    def __init__(self, layout: list[dict]):
        self.fields = []
        occupied = set()
        names = set()
        spans = {}
        self.overlays = {}
        self.length = 0
        for definition in layout:
            if definition.get("pic") is None:
                continue
            field = parse_pic(definition["pic"], definition.get("usage", "DISPLAY"))
            if field.usage == "BINARY":
                raise ValueError(f"BINARY is not supported in file records: {definition['name']}")
            name = definition["name"]
            offset = definition.get("offset")
            occurs = definition.get("occurs", 1)
            length = definition.get("length", field.length * occurs)
            if (not isinstance(offset, int) or offset < 0 or
                    not isinstance(occurs, int) or not 1 <= occurs <= 4096 or
                    length != field.length * occurs or name in names or
                    definition.get("dimensions") or (field.signed and field.category == "numeric" and field.usage == "DISPLAY")):
                raise ValueError(f"unsupported or inconsistent layout for {name}")
            indices = set(range(offset, offset + length))
            alias = definition.get("redefines")
            if alias:
                if alias not in spans or spans[alias] != (offset, length):
                    raise ValueError("overlay must exactly match an earlier elementary field span")
                self.overlays[name] = alias
            elif occupied & indices:
                raise ValueError(f"overlapping record field: {name}")
            spans[name] = (offset, length)
            occupied |= indices
            names.add(name)
            self.fields.append((name, field, offset, occurs))
            self.length = max(self.length, offset + length)

    def encode(self, values: dict) -> bytes:
        record = bytearray(b" " * self.length)
        assigned = {}
        for name, field, offset, occurs in self.fields:
            if name not in values:
                continue
            value = values[name]
            items = [value] if occurs == 1 else value
            if not isinstance(items, (list, tuple)) or len(items) != occurs:
                raise ValueError(f"{name}: expected {occurs} values")
            for index, item in enumerate(items):
                if field.usage == "COMP-3":
                    raw = encode_packed(item, field)
                elif field.category == "numeric":
                    number = assign_decimal(_decimal(item), field.digits, field.scale)
                    if number < 0:
                        raise ValueError(f"{name}: negative unsigned DISPLAY")
                    raw = str(int(Fraction(number) * 10 ** field.scale)).zfill(field.digits).encode("ascii")
                elif field.category == "edited":
                    assign_decimal(_decimal(item), field.digits, field.scale)
                    raw = move(item, field).encode("ascii")
                else:
                    raw = move(item, field).encode("ascii")
                start = offset + index * field.length
                for position, byte in enumerate(raw, start):
                    if position in assigned and assigned[position] != byte:
                        raise ValueError("conflicting overlay field values")
                    assigned[position] = byte
                record[start:start + field.length] = raw
        for name, field, offset, occurs in self.fields:
            if any(position not in assigned for position in range(offset, offset + field.length * occurs)):
                raise ValueError(f"missing value for {name} or its overlay")
        return bytes(record)

    def decode(self, record: bytes) -> dict:
        if len(record) != self.length:
            raise ValueError(f"record width {len(record)}; expected {self.length}")
        result = {}
        for name, field, offset, occurs in self.fields:
            items = []
            for index in range(occurs):
                start = offset + index * field.length
                raw = record[start:start + field.length]
                if field.usage == "COMP-3":
                    item = decode_packed(raw, field)
                elif field.category == "numeric":
                    if not raw or any(c < 48 or c > 57 for c in raw):
                        raise ValueError(f"{name}: invalid DISPLAY digits")
                    item = _fraction_decimal(Fraction(int(raw), 10 ** field.scale))
                elif field.category == "edited":
                    item = raw.decode("ascii")
                    if not re.fullmatch(rf"[+-]\d{{{field.digits - field.scale}}}\.\d{{{field.scale}}}", item):
                        raise ValueError(f"{name}: invalid signed edited decimal")
                else:
                    try:
                        item = raw.decode("ascii")
                        move(item, field)
                    except (ValueError, UnicodeError) as exc:
                        raise ValueError(f"{name}: invalid text") from exc
                items.append(item)
            result[name] = items[0] if occurs == 1 else items
        return result


@dataclass(frozen=True)
class StringResult:
    value: str
    pointer: int
    overflow: bool


@dataclass(frozen=True)
class UnstringResult:
    values: tuple
    counts: tuple
    delimiters: tuple
    pointer: int
    tally: int
    overflow: bool


def _text(value):
    if not isinstance(value, str) or len(value) > 1024 * 1024:
        raise ValueError("text must be a string of at most 1 MiB")
    value.encode("ascii")
    return value


def string(parts, current: str, *, delimiters=None, pointer=1, on_overflow=None) -> StringResult:
    """Basic STRING into an existing ASCII receiver; pointer is COBOL's 1-based index."""
    current = _text(current)
    if not isinstance(parts, (tuple, list)) or len(parts) > 4096:
        raise ValueError("STRING requires at most 4096 source parts")
    if isinstance(pointer, bool) or not isinstance(pointer, int):
        raise ValueError("pointer must be an integer")
    delimiters = [None] * len(parts) if delimiters is None else delimiters
    if not isinstance(delimiters, (list, tuple)) or len(delimiters) != len(parts):
        raise ValueError("one delimiter (None for SIZE) is required per source")
    prepared = []
    for part, delimiter in zip(parts, delimiters):
        part = _text(part)
        if delimiter is not None:
            delimiter = _text(delimiter)
            if not delimiter:
                raise ValueError("empty STRING delimiter")
            part = part.split(delimiter, 1)[0]
        prepared.append(part)
    position = pointer - 1
    overflow = not 0 <= position < len(current)
    value = current
    if not overflow:
        for part in prepared:
            copied = min(len(part), len(current) - position)
            value = value[:position] + part[:copied] + value[position + copied:]
            position += copied
            if copied < len(part):
                overflow = True
                break
        pointer = position + 1
    if overflow and on_overflow is not None:
        on_overflow()
    return StringResult(value, pointer, overflow)


def unstring(source: str, targets, *, delimiter=" ", all_delimiter=False, pointer=1,
             current=None, on_overflow=None) -> UnstringResult:
    """Basic single-delimiter UNSTRING; untouched receivers retain current values."""
    source, delimiter = _text(source), _text(delimiter)
    if not delimiter:
        raise ValueError("empty UNSTRING delimiter")
    if not isinstance(targets, (list, tuple)) or not 1 <= len(targets) <= 4096:
        raise ValueError("UNSTRING requires 1..4096 receiver pictures")
    if isinstance(pointer, bool) or not isinstance(pointer, int):
        raise ValueError("pointer must be an integer")
    fields = [_pic(target) for target in targets]
    if any(field.category not in {"X", "A"} for field in fields):
        raise ValueError("basic UNSTRING supports text receivers only")
    if current is not None and len(current) != len(fields):
        raise ValueError("current must supply each receiver")
    values = [move(current[i], field) if current is not None else " " * field.length
              for i, field in enumerate(fields)]
    counts, delimiters = [0] * len(fields), [""] * len(fields)
    position, tally = pointer - 1, 0
    overflow = not 0 <= position < len(source)
    if not overflow:
        while position < len(source) and tally < len(fields):
            end = source.find(delimiter, position)
            token = source[position:] if end < 0 else source[position:end]
            counts[tally] = len(token)
            values[tally] = move(token, fields[tally])
            if end < 0:
                position = len(source)
            else:
                delimiters[tally] = delimiter
                position = end + len(delimiter)
                if all_delimiter:
                    while source.startswith(delimiter, position):
                        position += len(delimiter)
            tally += 1
        pointer = position + 1
        overflow = position < len(source)
    if overflow and on_overflow is not None:
        on_overflow()
    return UnstringResult(tuple(values), tuple(counts), tuple(delimiters), pointer, tally, overflow)


class SequentialFile:
    """Binary fixed-record sequential I/O, not LINE SEQUENTIAL or indexed I/O."""

    def __init__(self, path: Path | str, record_length: int, mode="INPUT", *, line_sequential=False):
        if not isinstance(record_length, int) or not 1 <= record_length <= 16 * 1024 * 1024:
            raise ValueError("invalid record length")
        self.path = Path(path)
        self.record_length = record_length
        self.line_sequential = bool(line_sequential)
        self.mode = mode.upper()
        if self.mode not in {"INPUT", "OUTPUT", "EXTEND"}:
            raise ValueError("mode must be INPUT, OUTPUT or EXTEND")
        self.status = "00"
        self._stream = None

    def open(self):
        if self._stream is not None:
            self.status = "41"
            raise ValueError("file already open")
        try:
            self._stream = self.path.open({"INPUT": "rb", "OUTPUT": "wb", "EXTEND": "ab"}[self.mode])
        except FileNotFoundError:
            self.status = "35"
            raise
        except OSError:
            self.status = "30"
            raise
        self.status = "00"
        return self

    def read(self):
        if self._stream is None or self.mode != "INPUT":
            self.status = "47"
            raise ValueError("file not open for input")
        try:
            record = (self._stream.readline(self.record_length + 3) if self.line_sequential
                      else self._stream.read(self.record_length))
        except OSError:
            self.status = "30"
            raise
        if not record:
            self.status = "10"
            return None
        if self.line_sequential:
            record = record.removesuffix(b"\n").removesuffix(b"\r")
            if len(record) > self.record_length:
                self.status = "04"
                raise ValueError("overlong LINE SEQUENTIAL record")
            if any(byte < 32 or byte > 126 for byte in record):
                self.status = "09"
                raise ValueError("LINE SEQUENTIAL supports printable ASCII records only")
            self.status = "00"
            return record.ljust(self.record_length, b" ")
        if len(record) != self.record_length:
            self.status = "04"
            raise ValueError("partial fixed-width record")
        self.status = "00"
        return record

    def write(self, record: bytes):
        if self._stream is None or self.mode not in {"OUTPUT", "EXTEND"}:
            self.status = "48"
            raise ValueError("file not open for output")
        if not isinstance(record, bytes) or len(record) != self.record_length:
            self.status = "44"
            raise ValueError("incorrect output record width")
        if self.line_sequential:
            if any(byte < 32 or byte > 126 for byte in record):
                self.status = "09"
                raise ValueError("LINE SEQUENTIAL supports printable ASCII records only")
            record = record.rstrip(b" ") + b"\n"
        try:
            self._stream.write(record)
        except OSError:
            self.status = "30"
            raise
        self.status = "00"

    def close(self):
        if self._stream is None:
            self.status = "42"
            raise ValueError("file is not open")
        try:
            self._stream.close()
        except OSError:
            self.status = "30"
            raise
        finally:
            self._stream = None
        self.status = "00"

    def __enter__(self):
        return self.open()

    def __exit__(self, *_):
        self.close()
