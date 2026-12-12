# Project status

Branch `twinrun-completion`. Work stays in the original checkout; no worktree.
Clearly's workspace daemon was disconnected for the build, so this file is the
durable ledger. Nothing was fabricated in Clearly.

## Completed

- **Analyzer** (`twinrun/analyze.py`): fixed-format parsing, COPY expansion,
  paragraphs, PERFORM call graph, data layouts, level-88, EVALUATE,
  STRING/UNSTRING, OCCURS, elementary REDEFINES, hazards, and fail-closed
  unsupported-construct reporting.
- **Runtime** (`twinrun/runtime.py`, `cobol_rt/`): PIC parsing, decimal
  assignment/rounding, MOVE, packed decimals, record codecs, sequential and
  line-sequential files, STRING/UNSTRING, DISPLAY, comparison, `API_REFERENCE`.
- **Gemini gateway** (`twinrun/gateway.py`): the only model boundary;
  structured-schema validation, bounded retries with jitter, `Retry-After`
  cap, response cache/replay, token/cost ledger, secret redaction.
- **Sandbox and comparison** (`twinrun/runner.py`): Docker-only execution with
  no network, read-only root, dropped capabilities and resource limits; output,
  file, separator and field-layout comparison; output-limit and deleted-input
  detection.
- **Pipeline** (`twinrun/engine.py`): frozen hash-verified corpus, per-paragraph
  translation with validated assembly, diff, bounded repair, mutation, trust
  labels, provenance, state persistence, HTML report and evidence ZIP.
- **Evidence and review** (`twinrun/evidence.py`): deterministic trust labels,
  sensitive sign-off, decision log bound to evidence hashes, escaped report.
- **API and CLI** (`twinrun/api.py`, `twinrun/cli.py`): health/sample/analyze/
  runs/decisions/pack endpoints; analyze/gen-inputs/translate/diff/mutate/repair/
  run/baseline/report/review/eval/serve commands.
- **Frontend** (`web/`): Next.js review UI connected to the real API: sample or
  file upload, byte-preserving binary seeds, copybooks, public-source consent,
  analysis/polling, review/decisions, evidence download; responsive layouts.
- **Samples**: `samples/m1_interest` (self-written MIT, planted hazards) and
  `samples/m2_carddemo` (real AWS CardDemo `CBCUS01C`, pinned commit, licence,
  provenance, conformance tests).
- **Docs**: `README.md`, this ledger, `decisions.md`, `docs/cobol_rt_limits.md`,
  `docs/pilot.md`, `LICENSE`, `.env.example`, `Makefile`.

## Verification (latest)

- Backend: `142 tests OK`, 7 Docker tests skipped without opt-in.
- Backend with `TWINRUN_INTEGRATION=1`: `142 tests OK` (none skipped).
- Web: 10/10 unit tests, ESLint, production build, 5/5 fixture browser tests and
  the opt-in real-backend browser test all pass.
- Live M1 with `gemini-3.5-flash`: 8/8 records, all six functions reached,
  trust `PARTIAL` (mutation survivors honestly block `TESTED`).
- Earlier `samples/fee.cbl` live run: 1/1 parity, `TESTED`.
- Docker image `twinrun-runtime:local` built and used by the suite.

## Evaluation

`make eval` runs B0, TwinRun and TwinRun-without-repair across five seeds on M1
and M2. Results are retained in `eval/results/` (`runs.json`, `runs.csv`,
`summary.json`, `README.md`); per-run directories are ignored by git.

<!-- EVAL_RESULTS -->

B1 practitioner timing is **not** fabricated. Five seeds are not five independent
model samples; identical requests intentionally reuse the response cache.

## Known limitations

- The supported COBOL subset is bounded; see `docs/cobol_rt_limits.md`. No
  signed DISPLAY overpunch, group-table codecs, general editing, BINARY usage,
  or full dialect sign/rounding modes.
- Parity is on the frozen corpus only; it is not equivalence and not a causal
  per-line result. Records are attributed at module level.
- The sandbox is local Docker; the API binds loopback and is not a multi-tenant
  service.
- CardDemo `CBCUS01C` exercises external-file semantics that require an adapter
  plan (see `docs/pilot.md`); it is not claimed as full real-world coverage.
- `gemini-3.5-flash-lite` produced repeated translation defects on M1; the
  verified run uses `gemini-3.5-flash`. Model choice is configuration and is
  recorded in each run.
