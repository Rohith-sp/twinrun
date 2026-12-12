# Project status

Updated 12 Dec 2026 on branch `fix/review-findings` (after merging
`twinrun-completion`). This file is the durable status ledger.

## Since the review (branch `fix/review-findings`)

- Generated corpus (deterministic, layout-driven) with a held-out split, on by
  default in CLI, API and evaluation.
- Oracle compiles the **original** source with `-I copybooks`; COBOL statement
  coverage from `-ftraceall`; trust labels use it.
- Field-level attribution of differences to paragraphs (FAILING = direct writer).
- Repair learns from training records only, gets expanded source, and passes
  the translation gates.
- `twinrun verify` (harness on its own), `make demo` (offline), B1 configuration,
  coverage-guided Gemini inputs (`--model-inputs`), integer counter arithmetic
  allowed in translations, review UI shows the new evidence.
- Evaluation: one shared corpus per module, independent model samples per seed,
  `request_timeout` 180 s.

### Offline measurement on recorded M1 outputs (no API calls)

| Candidate | Seeds only (8) | Generated corpus (224 train + 72 held-out) |
|---|---:|---:|
| B0 recorded one-shot Gemini | 8/8 | 285/296 (train 217/224, held-out 68/72) |
| TwinRun recorded `cobol_rt` translation | 8/8 | 296/296 |

COBOL statement coverage under the generated corpus: 38/46. The 8 unexecuted
statements are file-open, read and write error paths that input data can't
reach. Regression test: `tests/test_m1_regression.py`.

### Live evaluation, 12 Dec 2026 (`gemini-3.5-flash`, free tier, 3 samples per config)

Corpus: seed records plus generated records, with a quarter held out from repair.
Summaries are in `eval/live/` (M1) and `eval/live-m2/` (M2).

| Module | Config | Full parity (train + held-out) | Records matched | Notes |
|---|---|---:|---|---|
| M1 | B0 one-shot | 0/3 | 285–290 / 296 | negative zero; PIC 9(8) overflow |
| M1 | B1 B0 + repair | **3/3** | 296 / 296 | 1–2 repairs; general fixes, held-out 72/72 |
| M1 | TwinRun | 2/3 | 296 / 296 | 1 run failed closed: translation rejected by the cobol_rt arithmetic gate after retries; ~30–37k tokens per run vs ~8k for B0 + B1 |
| M2 | B0 one-shot | 2/2 completed | 280 / 280 | 1 run lost to Google HTTP 503 |
| M2 | B1 | 3/3 | 280 / 280 | no repair needed |
| M2 | TwinRun | 0/3 | — | fails closed: BINARY, declaratives, group REDEFINES outside the `cobol_rt` subset |

What it shows:
- One-shot translation is silently wrong on M1 every time. The generated corpus
  catches it, and the oracle-driven repair loop fixes it with changes that hold
  on records it never saw.
- `cobol_rt` translation is right first time when it runs, but costs about 4x
  the tokens and covers a narrower COBOL subset.
- M2 (CardDemo `CBCUS01C`) is a read-and-display program: one-shot is already
  correct on every data path. Its 31 unexecuted statements are I/O-error and
  abend paths no input can reach. The harness reports them as untested, so
  that's where a reviewer has to look.

Quota: the free tier allows 20 requests per day per model and project. All
responses are cached, so `--replay` and `make demo` cost nothing.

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

### Superseded results (`GEMINI_MODEL=gemini-3.5-flash`, before the review fixes)

> Superseded: these runs used only the 8 seed records, one cached model reply
> replayed for all five seeds, and Python-side coverage. Kept for the record.

| Module | Config | Runs | Failures | Best parity | Worst | Median |
|---|---|---:|---:|---:|---:|---:|
| m1_interest | B0 | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun-no-repair | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m2_carddemo | B0 | 5 | 5 | n/a | n/a | n/a |
| m2_carddemo | twinrun | 5 | 5 | n/a | n/a | n/a |
| m2_carddemo | twinrun-no-repair | 5 | 5 | n/a | n/a | n/a |

| Module | Config | Mutation | Coverage | Functions inspected/run | Hazard recall |
|---|---|---:|---:|---:|---:|
| m1_interest | B0 | n/a | 0.812 | 6 | 12/12 |
| m1_interest | twinrun | 0.950 | 0.667 | 6 | 12/12 |
| m1_interest | twinrun-no-repair | 0.950 | 0.667 | 6 | 12/12 |

Interpretation, without overclaiming:

- **M1 was too easy for B0.** The unconstrained baseline already reached full
  record parity on all five seeds. This module therefore measures the pipeline
  and hazard machinery, not the value of the repair loop.
- TwinRun also reached full parity; mutation survivors (mean score 0.95) keep
  every function below `TESTED`, so six functions per run need inspection.
- Repair made no difference on M1 because parity was reached before repair.
- Hazard recall against M1's twelve planted sites is 12/12. Precision is a lower
  bound because the planted list is not exhaustive.
- **M2 did not produce a usable comparison.** TwinRun correctly failed closed on
  unsupported BINARY/COMP, group REDEFINES and statement grammar. B0's one-shot
  translation timed out five times at the 30 s request budget, and all failures
  are retained in `runs.json` and per-run ledgers. This is an honest negative
  result, not a parity claim.
- Evaluation rows were served from the exact-request cache, so their token/cost
  columns are zero by design. The separate cold `out/m1-live8` run used **37,810
  tokens across 7 translation calls**; cost is unknown because no price is
  configured. B1 practitioner timing is not fabricated.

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
