# Analyzer and `cobol_rt` limits

This is a bounded implementation, **not the entire PRD subset and not a COBOL
compiler**. Python unit tests are not GnuCOBOL conformance evidence. No oracle
conformance percentage has been measured for these APIs.
The self-written eight-case DISPLAY fixture in `tests/test_runtime.py` has
been run against GnuCOBOL inside the Docker Sandbox; this is narrow evidence
for the listed formats, not general runtime conformance.

## Analyzer contract

`analyze(source: str, copybooks: Path | dict | None = None) -> dict` accepts
fixed-format source: indicator in column 7, code in columns 8–72, sequence
columns 1–6 and trailing identification columns ignored. `*` and `/` comment
lines are ignored. Continuation (`-`), debugging and other indicator lines are
reported unsupported, not reconstructed. Free-format source is not accepted.

`COPY name.`, `COPY 'name'.` and `COPY "name".` expand recursively from a
directory or a dictionary of source strings. Matching is case-insensitive;
extensions `.cpy` and `.cbl` are optional. Missing, ambiguous, cyclic, traversing,
out-of-directory symlink and over-depth COPYs raise named `ValueError`s. COPY
REPLACING and multi-line COPY directives are rejected. Limits: depth 32,
100,000 expanded lines per expansion.

All `line`, `start`, `end`, `line_start`, and `line_end` coordinates are
**1-based inclusive coordinates in `expanded_source`**. `source_map[index]`
maps expanded line `index + 1` to `{file, line}` in the original upload or
copybook. Paragraph `source` includes its header and ends before the next
paragraph header. A procedure body before any header is named `__MAIN__`.

Report fields:

- `paragraphs`: name, line/start/end, source, reads, writes, supported, unsupported.
- `data`: elementary definitions with name, line, level, PIC, usage, offset,
  length, occurs, parent and, when parsed, digits/scale/signed.
- `data_tree`: nested group and elementary descriptions; group length includes
  children. `conditions` inventories level-88 values and their parent.
- `calls`: explicit paragraph PERFORM edges, `{from, to, line}`.
  `fallthrough` is a separate, conservative list; conditional exits never prove
  fall-through impossible. Neither list is a complete control-flow graph.
- `ast`: a shallow statement inventory, not a compiler AST.
- `hazards`: id, kind/class, line/line_start/line_end, paragraph, reason.
  Declaration hazards have `paragraph: null`; use-site hazards are attached to
  paragraphs. Arithmetic hazards are conservative: they can be false positives.
- `unsupported`: line, construct, paragraph, optional reason. Global entries
  (`paragraph: null`) block every paragraph via its `supported` flag.
- `files`: SELECT declarations with `organization` (`SEQUENTIAL` or
  `LINE SEQUENTIAL`), original `assign`, status field, FD record name,
  `record_length`, rebased elementary `layout`, and detected OPEN modes.
- `input_layouts`: literal assigned input filename → rebased record fields.
  Output-only OPEN modes are excluded. Dynamic assignments are not guessed.

Layouts support elementary and group fixed OCCURS, unedited PIC, fixed leading
sign/decimal editing (`+999.99`) and COMP-3. Group table descendants retain
`dimensions: [{count, stride}, ...]`; their offset addresses the first instance.
Their own `length` is not multiplied by ancestor dimensions. Offsets are
in a single synthetic declaration-order address space; they are **not file
record offsets across multiple 01 records**. Select a single record's
elementary descendants and subtract its root offset before constructing a
`RecordCodec`, or use the already-rebased file layouts. Do not use all DATA
definitions as one file record. Equal-span elementary REDEFINES of an earlier
sibling retain the same offset, set `redefines`, and do not advance storage.
Read/write inventories include both aliased names. Generated code must use
shared bytes, not independent values. Group/unequal-span overlays are blocked.
Unsupported/ambiguous storage makes affected lengths/offsets `null` rather than
guessing binary widths. `layout_complete` reports whether elementary offsets
and lengths are known, **not whether all program syntax is supported**.

Explicit limitations include:

- COMP/COMP-5/BINARY, general edited pictures, SIGN clauses, group/unequal-span
  REDEFINES, variable OCCURS, qualified/duplicate names, special
  storage clauses and levels 66/78.
- INSPECT, reference modification, complex subscript expressions,
  PERFORM THRU, GO TO, SQL/CICS, CALL, SORT/MERGE and unrecognised verbs.
- Parenthesized arithmetic, intrinsic functions, parenthesized conditions,
  complex comparison phrases and rounding MODE variants.
- Physical-line wrapping is recognized for arithmetic and STRING/UNSTRING
  operands, with `ast.line_end`; other ambiguous continuation forms are blocked.
  Data descriptions can wrap at tokens.
- SELECT variants beyond simple fixed-record sequential declarations, multiple
  records per FD, FD clauses, indexed/relative files.

Recognized analysis syntax includes EVALUATE subjects (`ALSO`), WHEN choices,
ranges, conditions and OTHER; basic STRING/UNSTRING delimiters, receivers and
pointer/error clauses; numeric/name table subscripts; compound AND/OR and
abbreviated relational conditions; paragraph/UNTIL/VARYING/TIMES PERFORM; level88
values and RETURN-CODE. This is syntax/reference analysis for model translation,
**not execution semantics**. A `supported` flag does not certify runtime fidelity.

Read/write sets are syntactic, not path-sensitive. Group operands expand to
descendants, condition names include their parent storage, simple READ resolves
its FD record, and sequential operations write declared status fields.
Unresolved READ associations and data names block their paragraph. Unsupported
statements may still have partial inventories: do not treat those as complete.
Hazards are heuristics, not a promise that every drift site is found.

## Runtime API

Generated Python imports from `cobol_rt`; this reexports `twinrun.runtime`.
`cobol_rt.API_REFERENCE` is a compact, prompt-ready API contract. Implementation
source is `twinrun/runtime.py`; no helper here executes generated code.

```python
from decimal import Decimal
from cobol_rt import parse_pic, compute, move, RecordCodec

money = parse_pic("S9(5)V99", "COMP-3")
value = compute(Decimal("0.125"), money, rounded=True)  # Decimal("0.13")
text = move("AB", "X(4)")                              # "AB  "
```

- `parse_pic(picture, usage="DISPLAY") -> Pic`: 9/S9 with optional implied
  decimal V; all-X or all-A text; DISPLAY and COMP-3 aliases. Maximum expanded
  PIC length 4096. Fixed leading-plus editing (`+999.99`, including repeated
  9 counts) is also supported; general editing, P scaling, floating point or binary
  storage. A signed DISPLAY picture describes numeric precision only: the
  codec rejects it because overpunch/separate-sign representation is not
  implemented.
- `assign_decimal(value: Decimal, digits, scale, rounded=False)`: retained
  original API; truncates fractional digits toward zero, or rounds nearest
  with ties away from zero. Raises `OverflowError` on receiver overflow.
- `compute(value, target, rounded=False, current=None, on_size_error=None)`:
  arithmetic receiver assignment. Without a handler, overflow retains the
  low-order receiver digits. With a handler, overflow invokes the callback and
  returns unchanged `current`; callers must supply it. Unsigned assignment
  discards the sign. This policy needs oracle checking before fidelity claims.
- `add`, `subtract`, `multiply`: exact finite decimal arithmetic, independent
  of ambient Decimal precision. `compare(left, right)` returns -1/0/1 using
  numeric ordering for numeric pairs and space-padded byte ordering for text;
  it is not a full COBOL collating-sequence implementation. `divide(left, right, target=None,
  rounded=False)` is exact for terminating fractions; repeating fractions
  require a receiver PIC and are quantized to its scale using integer division.
  Zero divisor raises `ZeroDivisionError`. Division does not implement an
  ON SIZE ERROR callback or COBOL intermediate precision/dialect rules.
- `move(value, target, source_pic=None)`: elementary numeric alignment and
  high-order overflow truncation; unsigned sign dropping; text left alignment,
  right space padding and right truncation. Numeric-to-text requires source PIC
  and emits unsigned digits without an implied decimal point. Text-to-numeric
  accepts only a strict signed decimal string, not compiler-specific
  alphanumeric conversion. Fixed leading-plus edited receivers return signed
  zero-filled decimal text. No group MOVE, figurative constants, general edited
  conversion or other sign-position variants. PIC A is ASCII letters/spaces only.
- `display(value, pic) -> str`: stdout formatting, separate from the record
  codec. Unsigned `9V99` at 0.13 produces `"0.13"`, whereas physical record
  encoding produces `b"013"`. Numeric values are assigned to the receiver PIC
  with the same bounded, no-float semantics as `compute`; digits are zero-filled,
  implied V emits a decimal point, and signed numeric PIC emits a leading
  plus/minus: `S9(3)V99` gives `"+000.13"` or `"-000.13"`. Numeric storage usage
  COMP-3 does not change that stdout presentation. X/A text is padded/truncated
  through MOVE, fixed leading-plus edited PIC uses its existing MOVE formatting.
  No newline is added. Device/UPON options, signed negative-zero representation,
  locale decimal separators and general edited pictures are not implemented.
- Numeric values accept Decimal, int or decimal text, never float. Legacy
  `assign_decimal` accepts only finite Decimal. Inputs are bounded to 4096
  coefficient digits and absolute exponent, and text/integer lengths are checked
  before expensive conversion. Arithmetic also bounds intermediate/output size.
  Values beyond those bounds raise ValueError before Fraction/context allocation.
  No alternate rounding modes.
- `encode_packed(value, pic)` / `decode_packed(bytes, pic)` accept a COMP-3
  Pic object or a picture string (implicitly COMP-3). Encode quantizes with truncation and raises on overflow; positive
  signed C, negative D, unsigned F. Decode accepts positive C/F, negative D for
  signed fields, validates decimal nibbles, zero padding and exact width.
  Other hardware sign nibbles, negative unsigned and malformed packed values
  are rejected. Signed negative-zero storage is not preserved.
- `RecordCodec(layout).encode(dict) -> bytes` / `.decode(bytes) -> dict`:
  ASCII X/A, unsigned numeric DISPLAY, fixed signed edited decimal, COMP-3,
  elementary fixed OCCURS arrays. Exact widths and consistent lengths are required.
  Text decoding retains spaces; numeric decoding returns Decimal. Numeric
  encoding raises on overflow rather than silently repairing invalid corpus
  records. Gaps are space-filled. Group definitions without PIC are skipped;
  choose/rebase a single record first. Equal-span elementary `redefines` overlays
  are explicit exceptions to overlap rejection: encode accepts either view and
  rejects conflicting bytes if both are supplied; decode returns both views.
  An alias whose underlying bytes are invalid for its PIC fails decode.
  No EBCDIC, signed DISPLAY overpunch,
  variable records, group arrays, initial VALUE defaults or level-88 evaluation.
- `string(parts, current, *, delimiters=None, pointer=1, on_overflow=None)`
  returns frozen `StringResult(value, pointer, overflow)`. Sources/receiver are
  ASCII strings; each source delimiter is None (SIZE) or a nonempty string.
  Delimiter text is not copied. The receiver prefix/suffix are preserved;
  overflow copies available characters, advances the 1-based pointer by the
  amount copied and optionally calls the callback. Invalid pointers overflow
  without changing the receiver. Maximum 4096 sources and 1 MiB per text value.
- `unstring(source, targets, *, delimiter=" ", all_delimiter=False, pointer=1,
  current=None, on_overflow=None)` returns frozen
  `UnstringResult(values, counts, delimiters, pointer, tally, overflow)`.
  Receivers are X/A PICs; fields are padded/truncated via MOVE, counts report
  original token lengths, pointer is 1-based, tally counts assigned receivers.
  ALL collapses repeated occurrences of the single delimiter. Unassigned
  receivers retain `current` (spaces if omitted). Numeric receivers, multiple
  alternative delimiters and broader UNSTRING clauses are analysis-only: the
  helper does not implement them.
- `SequentialFile(path, record_length, mode="INPUT", *, line_sequential=False)`: context manager,
  `.open()`, `.read() -> bytes | None`, `.write(bytes)`, `.close()`, `.status`.
  INPUT/OUTPUT/EXTEND use binary fixed records with no separators by default.
  With `line_sequential=True`, input accepts LF/CRLF and a final unterminated
  line, pads short records, and rejects overlong records with status `04`.
  Output strips trailing spaces and emits LF. Only printable ASCII is accepted;
  controls/non-ASCII raise with status `09`. Tab expansion, control-byte escaping,
  compiler-specific overlong-line split/truncate settings and LS_FIXED are not
  implemented. This is a deliberately narrow default-mode line transport.
  EOF is None
  and status `10`; success `00`; short input `04`; missing file `35`;
  duplicate open `41`; close unopened `42`; wrong write width `44`;
  not open for input/output `47`/`48`; other OS I/O failures `30`.
  Except EOF, failures also raise and must be handled by generated control
  flow. Close sets status `00` on success. No optional files, locking, I-O mode,
  indexed access or full COBOL status table.

The PRD's complete subset, every GnuCOBOL edge case and IBM dialect parity are
**not implemented or claimed**. Keep unsupported paragraphs UNTESTED and exclude
them from translation by default. Passing these unit tests is not an output
parity verdict for a translated program.
