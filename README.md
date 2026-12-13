# TwinRun

**Any LLM can translate COBOL in seconds. TwinRun tells you whether the translation is right.**

TwinRun is a verification harness for COBOL-to-Python batch translations. It
runs the original program (GnuCOBOL, the oracle) and a Python candidate on the
same generated input records, diffs every output record and field, measures
which COBOL statements the inputs actually executed, and names the paragraphs
behind each difference. Gemini is the default translator, but the harness checks
any candidate: a one-shot LLM answer, a rule-based transpiler's output, or a
human edit.

> TwinRun claims **parity on tested inputs**, never equivalence. Generated code is
> an untrusted proposal; the model never decides whether its own output is good.

Built by Team Quantum Pickels for CODERED'26, Track 01, PS 01: Verified AI
Modernization of Legacy Code.

## Why the checking matters (measured, offline)

On `samples/m1_interest`, a recorded one-shot Gemini translation (B0) matched all
8 hand-written seed records. On TwinRun's generated corpus it fails 11 of 296
records: a negative zero printed as `-000.00` where COBOL prints `+000.00`, and a
`PIC 9(8)` date overflow where COBOL truncates to `00000000` and Python widens
the record to 45 bytes. The recorded TwinRun translation on `cobol_rt` matches
all 296. Reproduce without an API key:

```sh
make image && make demo
```

## Architecture

```mermaid
flowchart TB
  subgraph A["1 · PREPARE"]
    direction LR
    UI["Reviewer UI<br/>Next.js"] --> API["FastAPI<br/>run ledger"] --> AN["Analyze<br/>paragraphs, layouts,<br/>hazards"] --> TI["Gemini<br/>test inputs"] --> TR["Gemini<br/>translate per<br/>paragraph"] --> VAL["Validator<br/>cobol_rt allowlist"]
  end
  subgraph B["2 · VERIFY AND REVIEW"]
    direction LR
    SB["Docker sandbox<br/>GnuCOBOL original<br/>vs Python"] --> DF["Diff record<br/>by record<br/>train + held-out"] --> MU["Mutation +<br/>statement<br/>coverage"] --> HR["Human review<br/>accept / edit /<br/>reject"] --> EV["Evidence pack<br/>zip + SHA-256"]
    DF -->|mismatch| RP["Gemini repair<br/>bounded loop"]
    RP -->|re-run| SB
  end
  A ==> B
  classDef ai fill:#7a1f2b,stroke:#ff4d5e,color:#fff;
  classDef det fill:#1f2a44,stroke:#6c8cff,color:#fff;
  classDef hum fill:#14532d,stroke:#4ade80,color:#fff;
  class TI,TR,RP ai;
  class API,AN,VAL,SB,DF,MU det;
  class UI,HR,EV hum;
```

Red: Gemini proposes. Blue: deterministic code decides. Green: a human is involved.
All model calls go through one gateway (bounded retries with backoff, response
cache and replay, token and cost ledger). Generated code runs only inside the
no-network, read-only sandbox.

## How it works

1. **Analyze**: a deterministic parser maps paragraphs, copybook layouts,
   per-statement reads and writes, and hazards. It rejects unsupported
   constructs instead of guessing.
2. **Generate inputs**: deterministic records from the copybook layout (per-field
   boundaries, literals harvested from the PROCEDURE DIVISION, seeded random
   combinations). This step doesn't need a model and doesn't depend on the hazard
   list. Optionally (`--model-inputs`), Gemini proposes records that reach COBOL
   statements the corpus never executes; they're kept only if oracle coverage
   rises. Every fourth generated record is **held out**.
3. **Translate**: Gemini translates paragraphs into Python. Numeric and record
   semantics go through `cobol_rt`. Plain integer counters and indices may use
   ordinary arithmetic. Static gates reject floats, raw arithmetic on field
   values, unknown callees and wrong record widths.
4. **Execute and diff**: the original source compiles with its copybooks under
   GnuCOBOL with `-ftraceall`, in a no-network, read-only, resource-limited
   container. The Python runs in the same kind of container. Outputs are compared
   record by record and field by field, on the training and held-out splits.
5. **Measure**: statement coverage on the **COBOL oracle**, so a translation that
   drops a branch can't inflate its own coverage. Mutation testing asks whether
   the corpus would notice small faults.
6. **Repair** (bounded): Gemini sees only failing *training* records. Held-out
   records only enter the verdict, so special-casing visible records shows up as
   a held-out failure.
7. **Review**: per-function trust labels, an evidence report, and human
   accept, edit or reject decisions bound to evidence hashes.

### Trust labels (deterministic)

| Label | Rule |
|---|---|
| `TESTED` | Parity on training and held-out records, every COBOL statement of the paragraph executed, no surviving mutants |
| `PARTIAL` | Parity, but unexecuted COBOL statements or surviving mutants |
| `FAILING` | Outputs differ and the paragraph writes a differing field (data-flow suspect, not a proven cause) |
| `UNTESTED` | Missing evidence, unsupported constructs, or a failing module in which this paragraph is not a direct writer |

`SENSITIVE` (rounding, truncation, size error, sign, date, file status) is
independent and requires explicit sign-off.

## Quick start

**JarvisLabs public-IP hosting:** after pulling the deployment files on your
Ubuntu VM, run `bash scripts/deploy.sh`. It builds and starts the backend,
frontend and password-protected HTTP proxy with Docker Compose. See
[the deployment guide](docs/jarvislabs-demo.md) for setup, logs and updates.

Requirements: Python 3.11+, Docker, Node 20+ (for the UI), and a Gemini API key
for live translation.

```sh
python3 -m venv .venv
.venv/bin/pip install -e '.[test]'
make image                       # builds twinrun-runtime:local (GnuCOBOL + Python)
cp .env.example .env             # then pick a provider and set its key and model locally

make test                        # unit tests
make integration                 # Docker-backed conformance and execution tests
make demo                        # offline B0 vs TwinRun on M1, no key needed

# Verify any Python candidate against the COBOL (no model involved)
.venv/bin/python -m twinrun verify samples/m1_interest/program.cbl \
  --copybooks samples/m1_interest/copybooks --inputs samples/m1_interest/inputs \
  --candidate path/to/candidate.py

# Full Gemini pipeline
.venv/bin/python -m twinrun run samples/m1_interest/program.cbl \
  --copybooks samples/m1_interest/copybooks --inputs samples/m1_interest/inputs \
  --output out/m1 [--model-inputs]

.venv/bin/python -m twinrun serve # API and review backend
cd web && npm install && npm run dev
```

### Model providers

Gemini is the default. Groq, OpenRouter, OmniRoute (a local gateway across free tiers) and any
OpenAI-compatible endpoint also work: set `TWINRUN_PROVIDER`, `TWINRUN_MODEL` and that provider's
key in `.env` (see `.env.example`). Every response is validated against the same JSON schema and
cached per provider, so `--replay` stays free. Different models give different B0 numbers, so
report the provider and model with any result.

Never commit `.env`. Replay (`--replay`) is keyless and reads only cached,
validated model responses; it can't enable the network.

## Dashboard (`/dashboard`)

The dashboard walks one run as a batch job. It has ten job steps, from STEP010 ANALYZE to STEP100 EVIDENCE, and each step carries a condition code: RC 0000 clean, 0004 inspect, 0008 disagrees, 0012 failed closed, FLUSH not run. Every step opens its artifacts:

- the PERFORM graph, record byte layouts and hazards;
- the seed and generated corpus, with the train and held-out split;
- the oracle listing with execution counts, and the COBOL-to-Python pairs;
- differing records, split field by field;
- the repair diff, mutants, the trust reasons and the ledger.

**Compare** sets configurations × samples, seeds vs generated corpus, translation vs translation, and run vs run side by side. Failed runs stay in every comparison, with their reason.

The dashboard works in two modes:

- **Recorded (Vercel only).** `web/public/demo/` ships every recorded run, so the dashboard works with no backend. Rebuild it with `make dashboard-data`.
- **Live (bring your own key).** Under "Run with your key", pick any provider (Gemini, Anthropic, OpenAI, Groq, OpenRouter, Mistral, DeepSeek, Together, Cerebras, OmniRoute, Ollama or any OpenAI-compatible URL), paste a key, and press **Fetch models** to list the models that key can use, or type a model id. The run needs the Docker backend (`make api`).
  - The key travels only with that one run request. It is never written to config, the ledger or state files, and it is redacted from errors.
  - The browser keeps the key in sessionStorage only when you tick "remember".

### Deploying to Vercel

1. Import the repo and set **Root Directory** to `web`. The framework (Next.js) is detected automatically.
2. Optional: set `TWINRUN_API_URL` to a public HTTPS TwinRun backend. It is baked in at build time, so redeploy after changing it. Without it, the dashboard replays the recorded runs, and live runs can still target a backend URL typed in the dashboard.
3. On that backend, set `TWINRUN_CORS_ORIGINS=https://<your-app>.vercel.app` so the browser can call it directly, plus `TWINRUN_REVIEW_TOKEN`, HTTPS and rate limiting (see status.md).

## Main commands

| Command | Purpose |
|---|---|
| `twinrun verify` | **The harness**: check any `--candidate` Python against the COBOL; exits 2 on differences |
| `twinrun analyze` | Parse COBOL, copybooks, hazards and unsupported constructs |
| `twinrun gen-inputs` | Build the generated training and held-out corpus |
| `twinrun translate` | Translate and write `translation/program.py` |
| `twinrun diff` | Run oracle and Python, compare outputs, measure COBOL coverage |
| `twinrun mutate` | Run bounded mutation checks |
| `twinrun repair` | Propose and verify bounded repairs |
| `twinrun run` | Full pipeline with report and evidence |
| `twinrun baseline` | Unconstrained one-shot B0 baseline |
| `twinrun report` | Regenerate the HTML report |
| `twinrun review` | Record accept, edit or reject decisions |
| `twinrun eval` | B0, B1, TwinRun and TwinRun-no-repair, five model samples each |
| `twinrun serve` | FastAPI backend for the Next.js review UI and dashboard (`GET /api/runs/{id}/bundle`) |
| `make dashboard-data` | Export recorded runs to `web/public/demo/` for the dashboard |

## Evaluation

`make eval` builds one generated corpus per module and runs four configurations
on it, five seeds each. Each seed is sent with the configured sampling
temperature, so the five runs are separate model samples:

| Config | What it is |
|---|---|
| B0 | One-shot Gemini translation, no `cobol_rt`, no loop |
| B1 | B0 plus the same oracle-driven repair loop (isolates the loop's effect) |
| twinrun | Paragraph translation onto `cobol_rt`, with repair |
| twinrun-no-repair | Ablation without repair |

All runs, including API failures, stay in `eval/results/`. Results from before
the review fixes (8-record corpus, one cached sample) are superseded; see
[status.md](status.md).

## Samples

- `samples/m1_interest`: self-written MIT sample with copybooks, seeds and
  planted hazards.
- `samples/m2_carddemo`: real AWS CardDemo `CBCUS01C` pinned to commit
  `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`, with provenance and licence.

## Optional settings

- `TWINRUN_PRICE_INPUT_PER_M` / `TWINRUN_PRICE_OUTPUT_PER_M`: your model's price per million input/output tokens. Unset means cost is reported as unknown; TwinRun never assumes a price.
- `TWINRUN_REVIEW_TOKEN`: when set, the API rejects review decisions (401) unless the request has a matching `X-Review-Token` header. The web UI cannot send it, so inject it from a reverse proxy. It limits who can record decisions; it does not identify who signed off (the reviewer name is typed text).

## Documentation

- [PRD.md](PRD.md): requirements and evaluation plan.
- [status.md](status.md): current verification state and pending work.
- [decisions.md](decisions.md): architectural rationale.
- [docs/cobol_rt_limits.md](docs/cobol_rt_limits.md): exact runtime subset.
- [docs/pilot.md](docs/pilot.md): pilot usage notes.

## Licence

MIT. The CardDemo sample retains its upstream licence; see
`samples/m2_carddemo/LICENSE`.
