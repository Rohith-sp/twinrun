# Project status

## Current work: stages 1–3

Scope expanded by user: complete the PRD pipeline, API and connected review UI on branch `twinrun-completion`; commit and push incremental milestones. No additional worktree is used.

### Active work packages
- Parser/runtime and conformance: in progress.
- Gemini gateway, ledger, evidence and review guardrails: in progress.
- Container runner, mutation, corpus and orchestration: in progress.
- Real API-connected frontend: in progress.
- Clearly tracking could not connect to its daemon; this file is the local work ledger for all packages.
- Restricted runtime image built successfully with Python 3.12.12, GnuCOBOL 3.1.2 and coverage 7.13.0.
- Runner security/timeout/record tests, corpus/dependency tests and seeded mutation tests ran RED→GREEN.
- Commit `0937492` pushed to `origin/twinrun-completion`.
- Gateway/evidence package: cache-only keyless replay, structured-response retries, forced 429, full jitter/Retry-After, token accounting, unknown-price handling, append-only ledger, deterministic trust and sensitive review gates implemented with tests.
- Latest backend integration run: 114 tests passed including Docker conformance and full source→execution→report test.
- Frontend package: 8 API/client tests and lint passed in parent verification; child also reported build and 3 fixture-backed browser tests passing. Actual API/browser integration still being checked.
- Local `.env` credentials became available. A live Gemini structured-response health call succeeded. Initial live translation runs exposed unknown-pricing and source-range validation issues; failures retained in `out/fee/` ledgers, fixes test-driven. A subsequent live run correctly reported a real DISPLAY formatting mismatch rather than passing it.

- Planning: implementation plan in `docs/superpowers/plans/2026-12-12-stages-1-3.md`.
- Environment: Docker is available; `cobc` and pytest are not installed on the host. Tests use standard-library unittest.
- Built `Dockerfile.gnucobol` and ran `samples/fee.cbl` with GnuCOBOL in a network-disabled container; output was `0.13`.
- Added experimental fixed-format paragraph/ROUNDED inventory, decimal assignment, newline record comparison, basic translation validation and a minimal Gemini HTTP client. These are covered by test-first unit tests.
- Work now resides on branch `twinrun-completion` in the original checkout; changes remain uncommitted.
- **Stages 1–3 are not complete.** These components are building blocks, not a runnable translation pipeline.

## Pending

- Stage 1: expand the tiny fee example into the planned file-based batch sample with input corpus and copybooks; document reproducible setup.
- Stage 2: real subset parser, copybook handling, call graph, data access, hazard coverage and unsupported-construct rejection. The experimental inventory currently does **not** reject unsupported constructs and must not be used as a safety gate.
- Stage 2: comprehensive runtime and automated GnuCOBOL conformance suite; the decimal primitive is not yet conformance-verified.
- Stage 3: complete Gemini gateway (jitter, cache/replay, ledger, response handling and live verification), translation orchestration, isolated differential runner, ledger, provenance and reproducible baseline. The comparator currently handles newline-delimited records only, not field layouts. Translation validation is not a sandbox and does not detect every unsafe numeric operation.
- Later: real-world sample, mutation testing, review UI integration and evaluation.

## Credentials

Gemini API key and available model ID must be supplied locally later. Never commit the key.

## Verification

- `python3 -m unittest discover -s tests -v`: twelve tests passed.
- `docker build -f Dockerfile.gnucobol -t twinrun-gnucobol .`: succeeded.
- `docker run --rm --network none --mount type=bind,src="$PWD/samples",dst=/samples,readonly --entrypoint sh twinrun-gnucobol -c 'cobc -x -o /tmp/fee /samples/fee.cbl && /tmp/fee'`: printed `0.13`.
