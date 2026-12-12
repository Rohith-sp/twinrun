# TwinRun

Gemini proposes a Python translation of a COBOL batch program. GnuCOBOL runs the
original as the oracle, the Python runs in a locked-down container on the same
frozen inputs, and every verdict comes from a deterministic record-by-record
diff. A human reviews each function with the evidence beside it.

> TwinRun claims **parity on tested inputs**, never equivalence. Generated code is
> an untrusted proposal; the model never decides whether its own output is good.

Built by Team Quantum Pickels for CODERED'26, Track 01, PS 01: Verified AI
Modernization of Legacy Code.

## How it works

1. **Analyze** — a deterministic parser maps paragraphs, copybook-expanded data,
   call dependencies and hazards, and rejects unsupported constructs instead of
   guessing.
2. **Translate** — Gemini translates one paragraph at a time into Python that
   calls the bounded `cobol_rt` numeric/record helpers. The engine assembles the
   module and validates callees, imports and file widths before execution.
3. **Execute** — GnuCOBOL compiles and runs the original in a container; Python
   runs in a separate container with no network, read-only root, dropped
   capabilities and memory/PID/CPU limits.
4. **Diff** — stdout, exit status, files and field layouts are compared on a
   frozen, hash-verified input corpus. Mutation testing then asks whether the
   tests would notice small behavioral changes.
5. **Review** — an operator accepts, edits or rejects each function. Trust labels
   (`TESTED`, `PARTIAL`, `UNTESTED`), sensitive-construct sign-off and the full
   ledger are included in an escaped HTML report and an evidence ZIP.

## Quick start

Requirements: Python 3.11+, Docker, Node 20+ (for the UI), and a Gemini API key
for live translation.

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
make image                       # builds twinrun-runtime:local (GnuCOBOL + Python)
cp .env.example .env             # then set GEMINI_API_KEY and GEMINI_MODEL locally

make test                        # unit tests
make integration                 # Docker-backed conformance/execution tests
.venv/bin/python -m twinrun analyze samples/m1_interest/program.cbl \
  --copybooks samples/m1_interest/copybooks
.venv/bin/python -m twinrun run samples/m1_interest/program.cbl \
  --copybooks samples/m1_interest/copybooks \
  --inputs samples/m1_interest/inputs \
  --output out/m1
.venv/bin/python -m twinrun serve # API + review backend
cd web && npm install && npm run dev
```

Never commit `.env`. Replay (`--replay`) is keyless and reads only cached,
validated model responses; it cannot enable the network.

## Main commands

| Command | Purpose |
|---|---|
| `twinrun analyze` | Parse COBOL, copybooks, hazards and unsupported constructs |
| `twinrun gen-inputs` | Generate/validate seed corpus records |
| `twinrun translate` | Translate and write `translation/program.py` |
| `twinrun diff` | Run oracle + Python and compare outputs |
| `twinrun mutate` | Run bounded mutation checks |
| `twinrun repair` | Propose and verify bounded repairs |
| `twinrun run` | Full pipeline with report and evidence |
| `twinrun baseline` | Unconstrained B0 baseline for evaluation |
| `twinrun report` | Regenerate the HTML report |
| `twinrun review` | Record accept/edit/reject decisions |
| `twinrun eval` | Five-run B0 / TwinRun / no-repair comparison |
| `twinrun serve` | FastAPI backend for the Next.js review UI |

## Samples and evaluation

- `samples/m1_interest` — self-written MIT sample with copybooks, seeds and
  planted hazards. Its legacy date rule is intentionally numeric and must be
  preserved, not "fixed".
- `samples/m2_carddemo` — real AWS CardDemo `CBCUS01C` pinned to commit
  `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`, with provenance and licence.
- `make eval` runs B0, TwinRun and TwinRun-without-repair over five seeds and
  retains failures in `eval/results/`. Five seeds exercise different generated
  inputs and mutation draws; they are not five independent model samples.

A live end-to-end M1 run with `gemini-3.5-flash` reached 8/8 record parity with
mutation survivors reported honestly as `PARTIAL`. Smaller models produced
translation defects that the fail-closed validators caught.

## Optional settings

- `TWINRUN_PRICE_INPUT_PER_M` / `TWINRUN_PRICE_OUTPUT_PER_M`: your model's price per million input/output tokens. Unset means cost is reported as unknown; TwinRun never assumes a price.
- `TWINRUN_REVIEW_TOKEN`: when set, the API rejects review decisions (401) unless the request has a matching `X-Review-Token` header. The web UI cannot send it, so inject it from a reverse proxy. It limits who can record decisions; it does not identify who signed off (the reviewer name is typed text).

## Documentation

- [PRD.md](PRD.md) — requirements and evaluation plan.
- [status.md](status.md) — current verification state and pending work.
- [decisions.md](decisions.md) — architectural rationale.
- [docs/cobol_rt_limits.md](docs/cobol_rt_limits.md) — exact runtime subset.
- [docs/pilot.md](docs/pilot.md) — pilot usage notes.

## Licence

MIT. The CardDemo sample retains its upstream licence; see
`samples/m2_carddemo/LICENSE`.
