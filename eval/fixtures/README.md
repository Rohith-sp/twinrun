# Independent fixture evidence

These golden expectations are reference-test inputs, not cached Gemini
responses, not generated translations, and not B0/TwinRun evaluation scores.

- `m1_interest.json`: hand-calculated exact output records for the planted
  rounding, sign, overflow, truncation and numeric-date cases.
- `m2_carddemo.json`: the real CBCUS01C output contract, preserving both
  DISPLAY sites. `{"input_record": n}` means the exact zero-based record
  from the current sample input, not a normalized or stripped version.

The independent Python references live beside each sample. Integration tests
compile the actual current COBOL and run both implementations through
`twinrun.runner.Sandbox`, then compare all captured outputs with these
expectations. They require `TWINRUN_INTEGRATION=1` and the already-built
`twinrun-runtime:local` image; no API credential is required.

GnuCOBOL parity here establishes a fixture/reference check on these inputs
only. It neither tests Gemini quality nor proves program equivalence.
