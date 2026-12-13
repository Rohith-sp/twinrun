"""Stable import target for generated programs; see docs/cobol_rt_limits.md."""

from decimal import Decimal

from twinrun.runtime import (
    Pic, RecordCodec, SequentialFile, add, assign_decimal, compare, compute, decode_packed,
    divide, encode_packed, move, multiply, parse_pic, subtract, string, unstring,
    StringResult, UnstringResult, API_REFERENCE, display, is_numeric, NUMERIC_API_NOTE, splice, REFMOD_API_NOTE,
    BINARY_API_NOTE, binary_peek, binary_poke,
)

__all__ = [
    "Pic", "RecordCodec", "SequentialFile", "add", "assign_decimal", "compare", "compute",
    "decode_packed", "divide", "encode_packed", "move", "multiply", "parse_pic", "subtract",
    "string", "unstring", "StringResult", "UnstringResult", "API_REFERENCE", "display",
    "is_numeric", "NUMERIC_API_NOTE", "splice", "REFMOD_API_NOTE", "BINARY_API_NOTE", "binary_peek", "binary_poke", "Decimal",
]
