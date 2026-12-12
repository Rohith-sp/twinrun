# M2: real AWS CardDemo customer-print batch

The runnable `program.cbl` is a narrowly adapted real public `CBCUS01C`,
not synthetic source. See [CONVERSION.md](CONVERSION.md) for provenance,
all modifications, the sequential I/O contract and untested error paths.
The original and its Apache licence notices are retained.

Run the same Docker-only checks as M1:

```sh
TWINRUN_INTEGRATION=1 python -m unittest discover -s tests -p test_conformance.py -v
```

No API key is used. The reference fixture is independently authored and must
not be presented as a Gemini-generated translation.
