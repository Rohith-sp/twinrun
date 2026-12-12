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

- Backend: 151 tests, Docker tests skipped without opt-in.
- Backend with `TWINRUN_INTEGRATION=1`: `151 tests OK` (none skipped).
- Web: 10/10 unit tests, ESLint, production build, 5/5 fixture browser tests and
  the opt-in real-backend browser test all pass.
- Live M1 with `gemini-3.5-flash`: 8/8 records, all six functions reached,
  trust `PARTIAL` (mutation survivors honestly block `TESTED`).
- Earlier `samples/fee.cbl` live run: 1/1 parity, `TESTED`.
- Docker image `twinrun-runtime:local` built and used by the suite.

## Evaluation

`make eval` runs B0, TwinRun and TwinRun-without-repair across five seeds on M1
and M2. Results are retained in `eval/results/` (`runs.json`, `runs.csv`,
`summary.json`, `README.md`); per-run directories are committed as retained evidence.

Known limit: `m2_carddemo` fails closed (COMP/BINARY, group REDEFINES, some PERFORM/READ/IF forms are outside the supported subset); B0 on M2 timed out against Gemini before the gateway timeout was raised to 120 s. Cached replays record `original_input_tokens`/`original_output_tokens`; older retained runs show 0 tokens because they only replayed.

<!-- EVAL_RESULTS -->

### Measured results (`GEMINI_MODEL=gemini-3.5-flash`)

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

## Remaining work (until hosted on Vercel)

Branch `audit-fixes` holds the audit fixes. Items below are what is left.

### Hosting plan (Vercel)

- Vercel can host only the Next.js app in `web/` (set the project root to `web`).
  The backend cannot run on Vercel: it needs Docker to run the sandbox
  (`--network=none --read-only --cap-drop=ALL`) and long-lived runs, which
  serverless functions cannot provide.
- Host the FastAPI backend on a Docker-capable machine (VM or container host),
  build `twinrun-runtime:local` there, and set `TWINRUN_API_URL` in Vercel to its
  public URL. The value is baked in at build time (`web/next.config.ts`), so
  redeploy after changing it.
- Before exposing the backend: put it behind HTTPS, set `TWINRUN_REVIEW_TOKEN`
  and inject the `X-Review-Token` header from a reverse proxy, restrict CORS/origins,
  and rate-limit `/api/runs`. The API currently has no auth or multi-tenant isolation.
- Set `GEMINI_API_KEY`, `GEMINI_MODEL` and the two price variables only on the
  backend host, never in the web project.

### Blocked on the team

- `GEMINI_API_KEY` and model name: needed to build and commit the replay cache,
  re-run M2 live, and time the repair loop and the mutation batching.
- Real model prices (`TWINRUN_PRICE_INPUT_PER_M`, `TWINRUN_PRICE_OUTPUT_PER_M`);
  cost is reported as unknown until set.
- Submission items: official PPT, 7-10 minute team video, form with repo and demo links.

### Engineering backlog

- **M2 CardDemo** still fails closed. Rejected constructs: indexed-file
  `SELECT`/`ORGANIZATION`/`FD`, `COMP`/`BINARY` (needs a binary codec in `cobol_rt`),
  group `REDEFINES`, `CALL`, and some `PERFORM`/`READ`/`IF` forms, plus reference
  modification. Bare `EXIT` is now supported. Each new construct needs an
  oracle-checked conformance test before the analyzer may accept it.
- **Review attribution:** no real auth. The optional token gates access but does
  not identify the signer; reviewer name is typed text.
- **Edit reruns** are synchronous (the client waits). Async rerun needs a
  background job with lock handover and UI polling.
- **Repair loop** repairs the whole program, because per-record function tracing
  is not inferred. A mutation check before accepting a repair adds nothing today:
  repair only runs when parity already fails.
- Sandbox scratch is a 32 MB tmpfs; very large programs or outputs fail with a
  clear error but are not supported.
- Eval evidence has zero recorded tokens for replayed runs; re-run live to refresh.
