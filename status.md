# Project status

## Blue UI consistency pass (13 Dec 2026)

- User selected the existing blue landing identity for the dashboard too.
  Replaced green terminal-style chrome with shared blue/navy/light surfaces,
  Inter UI, quieter tables, readable controls and compact mobile steps disclosure.
- Main/rail scroll independently; step switches reset content scroll. Mobile
  navigation closes and moves focus to evidence; header actions reveal their view.
- Corrected completed baseline subset warnings, actual applied repair counts,
  input/output record labels and live-vs-recorded run identity.
- Landing copy is immediately visible; removed decorative grid/glows/fake
  parity illustration and corrected stale Planned capability labels.
- Independent Impeccable audit/polish: contrast, navigation focus and module tab
  associations corrected. See `docs/ui-audit-2026-12-13.md`.
- Verified: 14 frontend units, 15 browser tests (1 opt-in skipped), lint/build;
  187 backend tests (11 integration opt-in skipped). Desktop/mobile/tablet renders
  inspected; no paid model calls or secrets included.

## JarvisLabs demo deployment (13 Dec 2026)

- Added `scripts/deploy.sh`: one-command Docker Compose setup/start, first-run
  demo password, existing `.env` preservation, status/logs/check/stop commands.
- Added explicit-copy app Dockerfiles and authenticated Caddy public-IP HTTP
  proxy. Only port 80 is public; backend/frontend use private Compose networking.
- Sandbox staging is shared at identical `/var/tmp/twinrun` paths so the host
  Docker daemon can bind sibling containers correctly.
- No host venv/Node installation needed. SSH keys and env files excluded from
  build context; deployment login remains Git-ignored.
- Guide: `docs/jarvislabs-demo.md`. HTTP remains unencrypted; use backend env
  credentials and public sample data only. No live provider calls in smoke tests.
- Clearly identity login still cannot connect to its daemon; local tracking used.
- Verified locally: 187 backend tests (including Docker integration), 10 frontend
  tests, both application image builds, healthy three-service stack, authenticated
  dashboard/API/demo-data routing and anonymous denial, and real sibling sandbox.
- Keyless M1 reference verification inside the deployed backend: 296/296 parity
  (224 training, 72 held out), 38/46 COBOL statements covered.
- Local Docker bridge DNS/published-port forwarding is impaired: image builds
  used a test-only host-network override; routing was checked inside the Compose
  network. VM public-IP reachability still requires the final Ubuntu smoke check.
  Test stack stopped afterward. No provider credentials or paid model calls used.

Updated 12 Dec 2026 on branch `fix/review-findings` (after merging
`twinrun-completion`). This file is the durable status ledger.

## Dashboard and bring-your-own-key (12 Dec 2026)

- Merged `audit-fixes` into `fix/review-findings`:
  - batched mutants reuse the traced oracle;
  - sandbox kill by process group, and the SELinux `:z` mount;
  - pricing env variables and the review token.
- Per-run LLM settings (`llm` on `POST /api/runs`): provider, model, base URL and key. The key is never persisted. A non-HTTPS base URL is refused unless `TWINRUN_ALLOW_HTTP_LLM=1`.
- Native Anthropic provider (official SDK), plus optional CORS via `TWINRUN_CORS_ORIGINS`.
- `GET /api/runs/{id}/bundle` returns one run as a JSON document for the dashboard (`twinrun/bundle.py`).
- `/dashboard` (Next.js) is a job-log walkthrough with condition codes. It has a module map (PERFORM graph, record layouts, hazards), five comparison views, and live runs with model listing (`POST /llm/models`, a Next route, so it works on Vercel).
- `make dashboard-data` exports 24 eval runs and 3 offline runs to `web/public/demo/` (4.5 MB). It has been checked for secrets and local paths.
- Design record: `PRODUCT.md` and `DESIGN.md` (Impeccable).
- Verified:
  - backend 181 tests OK, also with `TWINRUN_INTEGRATION=1`;
  - web: tsc, ESLint, production build, 10/10 unit tests, 9 browser tests including 4 for the dashboard;
  - a keyless replay job sent through the web proxy reached the backend and stopped at translate with "no cached response", as it should without a key. A paid live run with a real key has not been made yet.
- Gap: batch eval runs were recorded without Python coverage, so the dashboard shows "not measured" for those. Fresh runs have it.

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
| M2 | TwinRun | 0/3 | — | recorded runs fail closed (predate analyzer); analyzer now accepts BINARY + byte-overlay group REDEFINES, offline reference parity 260/260 on tested inputs; live re-run pending |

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

## Remaining work (until hosted on Vercel)

Branch `audit-fixes` holds the audit fixes. Items below are what is left.

### Done since the review (this round)

- Live tab: paste, edit or upload your own COBOL; Python appears beside it when translation finishes.
  Polling stops on unmount and after 5 failures. Uploads keep their bytes.
- SSRF guard: a custom LLM base URL (backend `POST /api/runs` and the web `/llm/models` route) must
  be https and resolve only to public addresses. Residual risk: DNS rebinding between the check and
  the request; put the backend behind an egress allowlist when hosted.
- Dashboard: model fetch no longer overwrites newer settings; index load cancels on unmount; a missing
  live run shows a message instead of a permanent skeleton; run ids are URL-encoded.
- Comparison grid is labelled as the live-model subset. The full table is `eval/results/README.md`.

### Left for the hosting person (in order)

1. VM with Docker; `make` the runtime image `twinrun-runtime:local`; run the API (`uvicorn`) under a service manager.
2. Reverse proxy with HTTPS; inject `X-Review-Token`; set `TWINRUN_REVIEW_TOKEN`, `TWINRUN_CORS_ORIGINS` (the Vercel origin); rate-limit `/api/runs`.
3. Backend env: `GEMINI_API_KEY`, `GEMINI_MODEL`, `TWINRUN_PRICE_INPUT_PER_M`, `TWINRUN_PRICE_OUTPUT_PER_M`. Never in Vercel.
4. Vercel project root `web`, env `TWINRUN_API_URL` = backend URL, then redeploy (baked at build time).
5. Smoke test: Live tab with a key, run M1, open the step view; confirm the sandbox runs with no network.
6. Re-run the evaluation live to refresh tokens and M2, then rebuild the demo data (`make dashboard-data`).

### M2 CardDemo plan (not started in code; analysis done)

Current `analyze()` rejections for `samples/m2_carddemo/program.cbl` (the file is an adapter and must not be edited to dodge them):

1. `AUTHOR.` and other IDENTIFICATION paragraphs flagged as `DECLARATIVE SYNTAX` (line 26).
2. Digit-leading paragraph names (`0000-`, `1000-`, `9000-`): `_NAME` and `_TOKEN` in `twinrun/analyze.py` need a letter first, so their bodies fold into `__MAIN__`. The Python name mapping (`engine.py:36`, prompts, validator, coverage, mutation, trust, review UI) needs a deterministic prefix such as `p_1000_...`.
3. `READ file INTO identifier`.
4. `IF ... OR ...` continued on the next line, and class condition `NOT NUMERIC`.
5. Reference modification with literal offset and length (`IO-STATUS-04(1:1)`), bounds-checked at analyze time.
6. `BINARY` / `COMP` / `COMP-4` value semantics. Probe GnuCOBOL truncation first. `COMP-1/2/3/5` stay rejected.
7. Group `REDEFINES` of a `BINARY` item by `PIC X` children. Needs a byte codec in the runtime. Hardest; sits on the error-path status decoder.

Rules: re-run `analyze()` after every fix (the list shifts); each accepted construct needs a GnuCOBOL-oracle conformance test under `TWINRUN_INTEGRATION=1`; add new runtime helpers to the translation prompt contract and validator allowlist; unreachable paragraphs may not be skipped. Prove with `--translation-file samples/m2_carddemo/reference.py`. A live LLM run on M2 still needs a provider key, and replay-cache prompts will miss once the analyzer output changes. If step 7 stalls, ship 1-6 and report M2 as rejected only for the BINARY/REDEFINES overlay. Do not overwrite `eval/results` M2 rows; add a "superseded" note.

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

### Open issues and risks (known, not fixed)

- **Demo data is a subset.** `scripts/build_dashboard_data.py` reads only `eval/live*/runs.json`. The headline replay runs in `eval/results` are not in the dashboard, and their keys (`module.config.seed`) would collide with the live ones. Fix: key them under a separate prefix (for example `replay.`) and show both tables. Until then the Compare grid carries a subset label.
- **M1 twinrun seed 2** fails in the live data ("numeric arithmetic on COBOL values must use cobol_rt") while `eval/results` shows 5/5 OK for M1. These are different runs (live model versus replay), not a contradiction, but the UI does not reconcile them.
- **SSRF guard has a DNS-rebinding window** (both `twinrun/api.py` `check_llm_url` and `web/app/llm/models/route.ts`): the host is resolved once for the check and again by the HTTP client. Hosting should add an egress allowlist or pin the resolved address.
- **The review token gates access, it does not identify the signer.** Reviewer name is free text; there is no per-user auth, and no multi-tenant isolation of runs.
- **No rate limiting** on `/api/runs`; each run can spend the caller's provider quota or the backend's key.
- **Per-run keys are held in memory** on the backend for the life of the run; they are never written to disk or logged, but a process dump would contain them.
- **Playwright**: the default config expects Chromium build 1259; this machine has 1255. Run e2e with a temporary config that sets `executablePath`. `flow.spec.ts` and `real-backend.spec.ts` were not re-run after the latest dashboard edits.
- **Live view is not streaming.** Python appears when the translate step finishes, not paragraph by paragraph. Streaming needs the backend to expose partial `program.py` or per-paragraph events.
- **Replay cache will miss** after any analyzer change, because prompts include analyzer output. Rebuild it with a real key after the M2 work.

### Detailed to-do, in order

Needs the team (not code):
1. Provider key and model name; real price rates for `TWINRUN_PRICE_INPUT_PER_M` and `TWINRUN_PRICE_OUTPUT_PER_M`.
2. Backend host: Docker VM, build `twinrun-runtime:local`, HTTPS reverse proxy, token and CORS settings (see "Left for the hosting person").
3. Vercel project (root `web`), `TWINRUN_API_URL`, redeploy.
4. Submission: official PPT, 7-10 minute video with all members visible, Google Form with repo and demo links.
5. Decision on M2 scope: ship fail-closed as the honest second case, or do the analyzer work below.

Engineering, after hosting works:
1. Add `eval/results` to the dashboard under its own key prefix; reconcile the two tables.
2. M2 analyzer work (plan above). Expected result without the BINARY/REDEFINES overlay: M2 rejected only on the error-path status decoder.
3. Rate limiting and per-user auth; reviewer identity from auth, not typed text.
4. Async edit reruns (background job, lock handover, UI polling).
5. Per-function repair (needs per-record function tracing); `PERFORM THRU`.
6. Streaming translation view.
7. Deterministic cached evidence and token counts for replayed runs.
8. Pin resolved addresses for the LLM base URL check.

