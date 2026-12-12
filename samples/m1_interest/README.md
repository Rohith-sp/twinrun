# M1: interest and statement batch

Self-written, MIT-licensed fixture. This is a complete small fixed-format
batch, not a padded 300-line claim. It reads `input.dat`, writes `output.dat`,
and emits no normal stdout. All data is fictional.

Input: 39 ASCII characters per line: account ID (6), sign (1), balance
magnitude in cents (7), cycle rate scaled by 10,000 (5), numeric YYYYMMDD
(8), customer label (12). Only `-` negates the balance. Copybooks are the
record-layout authority. Seed records have no trailing spaces.

Output: ID (6), label truncated to 8, status (1), signed interest (7,
including decimal point), signed balance (9), unsigned interest in cents (5),
numeric next date (8), newline. Status A = normal, O = interest overflow,
B = balance overflow, D = outside the permitted numeric date range.
Later checks override earlier status. ON SIZE ERROR preserves the receiver;
interest starts at zero and the balance receiver starts at the input balance.

The legacy date rule is intentionally **numeric increment**, not civil-date
arithmetic. `20261231` becomes `20261232`, `20260229` becomes `20260230`.
This is behavior to preserve and flag for review, not correct banking advice.
The date range check does not validate month lengths or leap years.

`planted-hazards.json` identifies exact source sites for detection evaluation.
`reference.py` is an independently authored reference (not Gemini output);
it intentionally does not depend on `cobol_rt`, to avoid sharing arithmetic
bugs with the runtime under test. It must never be reported as a generated
translation or counted in B0/TwinRun model scores.

Run Docker-only oracle/reference checks from the repository root:

```sh
TWINRUN_INTEGRATION=1 python -m unittest discover -s tests -p test_conformance.py -v
```

No API credential is needed. Provenance `commit: null` means self-written,
not an unverifiable upstream hash; the evaluation provenance should record
the actual repository revision and content hashes.
