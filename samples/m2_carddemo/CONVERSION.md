# AWS CardDemo CBCUS01C: complete conversion notes

## Provenance

This is a real AWS CardDemo batch program, **not a synthetic CardDemo
look-alike**. Upstream revision:
`59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`.

- [Original COBOL](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cbl/CBCUS01C.cbl)
  is retained byte-for-byte in `original/CBCUS01C.cbl`.
- [Original copybook](https://github.com/aws-samples/aws-mainframe-modernization-carddemo/blob/59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e/app/cpy/CVCUS01Y.cpy)
  is retained byte-for-byte in `copybooks/CVCUS01Y.cpy`.
- Upstream `LICENSE` and `NOTICE` are retained. The program's Amazon
  copyright and Apache-2.0 notice are retained in original and adapter.
- `upstream.sha256` records hashes of the unmodified downloaded files.

## Every adapter change

Compare `original/CBCUS01C.cbl` with `program.cbl`:

1. Added two fixed-format comments identifying the modification.
2. Replaced the DD-name assignment `CUSTFILE` with literal `"input.dat"`.
3. Changed indexed organization to `LINE SEQUENTIAL`, and removed
   `RECORD KEY IS FD-CUST-ID`. Access remains sequential. Input must already
   be in exported key order. No indexed lookup, alternate key, duplicate-key
   enforcement, VSAM control information, or concurrent update is modeled.
4. Replaced the z/OS-only `CEE3ABD` call with `MOVE 12 TO RETURN-CODE`
   and `STOP RUN`. This is a declared portability change on the error path,
   not a claim of identical mainframe abend behavior.

No business paragraph, customer field, EOF check, status reporting logic,
or DISPLAY site was otherwise removed or rewritten. In particular the
original displays each successful record **twice** (inside GET-NEXT and in
the main loop). This perhaps surprising behavior is intentionally preserved.
The unused binary/REDEFINES status decoder is also retained and may be
reported unsupported by a subset analyzer; it must not be silently claimed
as verified by the seed corpus.

## Input and output contract

`inputs/input.dat` contains fictional, sorted, exactly 500-character ASCII
customer records, each followed by LF. Fields are from the real copybook.
SSNs, phone numbers and account identifiers are dummy values, not people.
The filler is nonblank so exact record width is visible and preserved.
No upstream customer datasets or credentials are included.

The source dataset's EBCDIC representation is **not** being tested: an
external export/transcode step is assumed. Newline-delimited records replace
VSAM records. Embedded newlines, CR, NUL and binary data are outside this
adapter's input contract.

There is no output file: stdout is the start banner, each full 500-character
record twice, then the end banner. EOF produces no duplicate stale record.
`reference.py` is independently written test/reference code, not a Gemini
translation; do not count its parity as B0 or TwinRun model performance.

## Scope of the realism check

CBCUS01C was chosen because it has a small, auditable I/O conversion with
no monetary calculations, SQL or CICS dependencies. It checks real source,
copybook expansion, control flow, fixed-width moves, EOF and output
preservation, **not** real-world financial conversion difficulty.
If B0 passes it, report that the module is too easy; do not imply a full
CardDemo migration. Missing-file and nonnumeric vendor status decoding are
not covered by normal seed parity. GnuCOBOL is not IBM Enterprise COBOL.
