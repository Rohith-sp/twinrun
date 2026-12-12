# TwinRun: Product Requirements Document

| | |
|---|---|
| **Product** | TwinRun: verified COBOL to Python batch translation with Gemini |
| **Event** | CODERED'26, Track 01 (Gemini AI & Google Cloud), Niveus Solutions / NTT DATA Google Cloud BU, PS 01 |
| **Direction** | 01, Legacy batch translation |
| **Team** | Quantum Pickels (team leader: Rohith S Panchamukhi) |
| **Status** | v0.2 (12 Dec 2026): harness-first revision after plan audit and code review |
| **Date** | 8 December 2026 (v0.1), 12 December 2026 (v0.2) |
| **Finals** | 28–29 December 2026, BMSIT&M, Bengaluru |
| **Related** | Round 1 slides (`TwinRun_CODERED26.pptx`), internal reference PDF (`Proofline_Architecture.pdf`, reference only) |

> **Status of numbers.** Every target in this document is a goal. No measured results exist yet. Anything labelled "measure" must come from a run recorded in the run ledger, not from this document.

---

## 1. Summary

TwinRun helps a modernization engineer decide whether an AI-translated COBOL batch program can be merged. Gemini translates the program to Python one paragraph at a time. TwinRun then runs the original COBOL (compiled with GnuCOBOL) and the Python translation on identical input files and compares the output record by record. The verdict on every function comes from executing code, never from a model. A human reviews each function with its evidence and accepts, edits or rejects it.

**Positioning.** Translating COBOL with an LLM is now a commodity. Knowing whether the translation is right is not. TwinRun is a **verification harness first** (`twinrun verify` checks any Python candidate, whoever or whatever wrote it) and a Gemini translation pipeline second. The ideas that make it different from "ask an LLM to translate this":

1. **Inputs that don't depend on predicting the bug.** The oracle is executable, so any record where outputs differ is a defect. The corpus is generated deterministically from the copybook layout (field boundaries, harvested literals, seeded random combinations), extended by Gemini records that reach COBOL statements nothing has executed yet. Hazards inform review; they don't limit testing.
2. **Coverage measured on the COBOL, not the translation.** GnuCOBOL statement traces show which parts of the original program the corpus exercised. A translation that drops a branch can't inflate its own coverage.
3. **A split between what the model sees and what judges it.** Repair sees failing training records only; held-out records decide the verdict.
4. **A tested runtime as the translation target.** Field data, numeric and record semantics go through `cobol_rt` (`decimal`-based, conformance-tested against GnuCOBOL). Gemini writes the control flow.
5. **Localised evidence.** Differing output fields are traced to the paragraphs that write them.

Generated code is a proposal. TwinRun reports parity on tested inputs. It does not claim equivalence and does not certify anything for production.

## 2. Problem

### 2.1 Statement

Teams that inherit COBOL batch programs rarely have tests or documentation. An AI model can translate the code in minutes, but the result can compile and still change rounding, field truncation, dates, sign handling or fixed-width record layouts without any error. Checking the result today means an expert reading two programs side by side. That review is the slow, expensive step, and compilation proves nothing about behaviour.

### 2.2 Worked example

| | COBOL (GnuCOBOL) | Naive Python |
|---|---|---|
| `COMPUTE FEE ROUNDED = AMOUNT * 0.025`, `AMOUNT = 5.00`, exact result 0.125 | `0.13` (ROUNDED sends a tie away from zero) | `round(0.125, 2)` gives `0.12` (Python rounds ties to the even digit; binary floats make it worse) |

One cent per record looks small until a nightly job processes a million records. The code compiles, the output looks plausible, and nobody notices until the ledgers disagree.

### 2.3 Evidence required for the bottleneck claim

The brief requires the bottleneck to be substantiated by a public sample, cited industry material or practitioner feedback. TwinRun will cite:

- IBM Research, *Automated Testing of COBOL to Java Transformation* (arXiv 2504.10548, FSE 2025 industry track).
- IBM Research, *Quality Evaluation of COBOL to Java Code Transformation* (arXiv 2507.23356).
- AWS Open Source Blog, *Introducing Open Source AWS CardDemo* (Apache-2.0 sample used as M2).
- Our own measured B0 divergences on M1 and M2 (section 12), which is the primary evidence once collected.
- Practitioner feedback, if obtained before finals. If not obtained, the deck and README state this as an assumption.

No market-size figures are quoted without a cited source.

## 3. Users and workflow

### 3.1 Primary user

**Modernization engineer** reviewing an AI-translated batch module before merge. Input: a COBOL module, its copybooks and sample input files. Output: a Python module plus evidence the engineer can inspect and act on in the next modernization step.

### 3.2 Supporting stakeholders

| Stakeholder | Interest |
|---|---|
| QA lead | Coverage and mutation score of the safety-net corpus |
| Security reviewer | SENSITIVE functions flagged for sign-off; secrets and data-handling posture |
| Application owner | Per-module cost, time and remaining manual work |

### 3.3 Workflow step

Reviewing an AI-translated batch module before it is merged.

`supply COBOL + inputs` → `Gemini translates paragraph by paragraph` → `run original and Python on same inputs, diff output` → `inspect source-linked evidence and remaining risks` → `accept, edit or reject each function` → `repeat the documented baseline evaluation`

### 3.4 User stories

| ID | Story |
|---|---|
| US-1 | As an engineer, I upload a COBOL program, copybooks and seed input so TwinRun can analyze it. |
| US-2 | As an engineer, I see which lines are hazardous (rounding, truncation, packed, dates, signs, file status) before any translation. |
| US-3 | As an engineer, I get one Python function per COBOL paragraph, each tied to its COBOL line range. |
| US-4 | As an engineer, I see exactly which output records differ and which COBOL line and hazard class explain them. |
| US-5 | As an engineer, I see a trust label per function so I know where to spend review time. |
| US-6 | As an engineer, I accept, edit or reject each function, and my decision is logged. |
| US-7 | As a QA lead, I see branch coverage and mutation score so I know how strong the corpus is. |
| US-8 | As an application owner, I see tokens, cost, time and retries per module from the ledger. |
| US-9 | As a security reviewer, I see which functions are SENSITIVE and that none can be marked accepted without explicit sign-off. |
| US-10 | As any user, I get a clear message for invalid input (non-COBOL file, missing copybook) and for API failure (429 or 5xx after bounded retries). |

## 4. Goals and non-goals

### 4.1 Goals

| ID | Goal | Measure |
|---|---|---|
| G1 | Beat a plain one-prompt Gemini baseline (B0) on output parity | Identical records / total records on a fixed corpus, same model, same inputs, same token budget |
| G2 | Reduce reviewer effort | Number of functions a reviewer must inspect by hand; manual fixes before parity |
| G3 | Make the safety net trustworthy | Mutation score and branch coverage reported next to every parity claim |
| G4 | Be honest and reproducible | One command (`make eval`) reproduces all tables; every run, retry and failure is in the ledger |
| G5 | Operate safely | Key never in repo, only public or synthetic code sent to Gemini, human approval gate, labelled uncertainty |

Targets (goals, not results): parity on every corpus record after repair, with each unresolved difference listed and traced to a COBOL line. If B0 already matches on a module, we report that and state the module was too easy.

### 4.2 Non-goals

- Full application migration or guaranteed-equivalence claims.
- CICS, embedded SQL, DB2, VSAM at runtime, IMS (VSAM is converted to sequential files and declared as a limit).
- IBM z/OS compiler fidelity. GnuCOBOL is the oracle, and claims stop at the tested inputs.
- Proprietary, client or employer code.
- Service decomposition, Cloud Run deployment and full CardDemo migration (roadmap only).
- A generic code-chat wrapper. Gemini sits inside a pipeline whose pass or fail is decided by execution.

## 5. Scope and assumptions

### 5.1 Supported COBOL subset (v1)

- Fixed-format source (columns 7–72), `COPY` expansion for copybooks.
- `IDENTIFICATION`, `ENVIRONMENT` (sequential `SELECT ... ASSIGN`), `DATA` (`FILE SECTION`, `WORKING-STORAGE`), `PROCEDURE` divisions.
- Data: `PIC 9`, `S9`, `V`, `X`, `A`; `COMP-3` (packed); `COMP` and `COMP-5` if time allows; `OCCURS` (fixed); `REDEFINES` (detected and flagged; handled only for simple cases); level 88 conditions.
- Statements: `MOVE`, `COMPUTE` (with `ROUNDED`, `ON SIZE ERROR`), `ADD`, `SUBTRACT`, `MULTIPLY`, `DIVIDE`, `IF/ELSE/END-IF`, `EVALUATE`, `PERFORM` (paragraph, `UNTIL`, `VARYING`, `TIMES`), `READ ... AT END`, `WRITE`, `OPEN`, `CLOSE`, `STRING`/`UNSTRING` (basic), `INITIALIZE`, `DISPLAY`, `STOP RUN`, `GOBACK`.
- File status codes on sequential files.

### 5.2 Unsupported constructs

The parser lists every unsupported verb it meets, with line numbers, in the analysis report. It never guesses. A module with unsupported verbs in a paragraph marks that paragraph UNTESTED and excludes it from translation unless the user opts to translate it as a flagged best effort.

### 5.3 Assumptions

- A1. File and database I/O is simplified to sequential files with fixed-width records.
- A2. Parity means identical output on the tested inputs, not proof of equivalence.
- A3. Free-tier Gemini quotas and model availability change. Model IDs are configuration, and the response cache plus replay is the mitigation.
- A4. A small synthetic module is easier than a real migration. M2 (CardDemo) narrows the gap, and the demo states the difference.
- A5. Only public, self-written or synthetic code is sent to Gemini.

## 6. Functional requirements

Priority uses MoSCoW. "Must" items are required for the demo.

### 6.1 Analyze (deterministic, no LLM)

| ID | Requirement | Priority |
|---|---|---|
| FR-A1 | Parse fixed-format COBOL and expand `COPY` copybooks. Reject non-COBOL input and missing copybooks with a specific error. | Must |
| FR-A2 | Build the paragraph call graph from `PERFORM` edges, with fall-through detection. | Must |
| FR-A3 | Record per paragraph the data items read and written. | Must |
| FR-A4 | Produce the hazard map (section 8.2): each site with line range, hazard class and reason. | Must |
| FR-A5 | List unsupported verbs with line numbers. | Must |
| FR-A6 | Emit a machine-readable analysis (`analysis.json`) and a human summary. | Should |

### 6.2 Test input generation (Gemini)

| ID | Requirement | Priority |
|---|---|---|
| FR-T1 | Coverage-guided Gemini inputs: given the COBOL statements the corpus never executed (from the oracle trace), ask Gemini for records that reach them. Keep a proposal only if oracle coverage rises. | Should (built) |
| FR-T2 | Validate every generated record against the copybook layout before use. Invalid records are dropped and counted in the ledger. | Must (if T1 built) |
| FR-T3 | Freeze and hash the corpus (user seed plus generated records) per run. | Must |
| FR-T4 | Allow the user to supply seed records, and to add or remove generated records. | Should |
| FR-T5 | **Primary corpus**: deterministic generator from the copybook layout (per-field boundaries, literals from the PROCEDURE DIVISION, seeded random combinations). No LLM, and independent of the hazard map. | Must (built) |
| FR-T6 | Hold out every fourth generated record. Repair never sees held-out records; the verdict includes them. | Must (built) |

### 6.3 Translate (Gemini)

| ID | Requirement | Priority |
|---|---|---|
| FR-X1 | Translate one paragraph at a time in call-graph (dependency) order. Prompt includes the paragraph, referenced data definitions, the `cobol_rt` API and already-translated callees. | Must |
| FR-X2 | Output is schema-checked JSON: `python`, `source_lines`, `assumptions`. A response that fails the schema is retried within the retry budget and then recorded as a failure. | Must |
| FR-X3 | All numeric and record operations must go through `cobol_rt`. A static check rejects raw `float`, `round()` and unbound arithmetic on COBOL fields in generated code. | Must |
| FR-X4 | Every generated function records model ID, prompt hash, attempt number and COBOL line range. | Must |
| FR-X5 | Generate a plain-English explanation per function tied to line ranges. | Should |

### 6.4 Differential run (deterministic, source of every verdict)

| ID | Requirement | Priority |
|---|---|---|
| FR-D1 | Compile the **original** source with its copybook directory under GnuCOBOL (`-ftraceall`) and run it on the corpus as the oracle. Capture output files, exit status, `DISPLAY` output and the statement trace. | Must (built) |
| FR-D2 | Run the Python translation on the same input files. | Must |
| FR-D3 | Compare outputs record by record. Report identical count, differing records, and for each difference the field, expected value and actual value. | Must |
| FR-D4 | Measure statement coverage of the **COBOL oracle** from the GnuCOBOL trace, per paragraph. Python coverage is informational only (it's circular: missing logic can't be uncovered). | Must (built) |
| FR-D7 | Attribute each differing output field to the paragraphs that write it (direct) and to their data-flow inputs (upstream suspects). | Must (built) |
| FR-D5 | Run both B0 and TwinRun through the same runner and the same corpus. | Must |
| FR-D6 | Enforce per-run timeouts and resource limits. A hang or crash in either program is a recorded result, not a pipeline failure. | Must |

### 6.5 Mutation check

| ID | Requirement | Priority |
|---|---|---|
| FR-M1 | Inject faults into the translated Python using the operator set in section 8.4 and rerun the corpus per mutant (oracle cached per corpus). | Could (built, capped at 12) |
| FR-M2 | Report mutation score = killed mutants / total non-equivalent mutants, listing survivors with line numbers. | Should |
| FR-M3 | Survivors downgrade the affected function's trust label to PARTIAL. | Should |

### 6.6 Classify differences and label trust

| ID | Requirement | Priority |
|---|---|---|
| FR-C1 | Group each mismatch by hazard class and COBOL line range. | Must |
| FR-C2 | Assign a trust label per function using the deterministic rules in section 8.5. | Must (basic), Should (full) |
| FR-C3 | Flag SENSITIVE functions: any function touching money rounding, dates, sign handling or error paths. SENSITIVE is independent of the other labels. | Must |

### 6.7 Repair loop (Gemini)

| ID | Requirement | Priority |
|---|---|---|
| FR-R1 | Send failing **training** records, the COPY-expanded source, data, runtime API and current Python to Gemini; request a full-module proposal. Held-out records are never sent. The proposal passes the same static gates as translation. | Should (built) |
| FR-R2 | At most N attempts per paragraph (default 3, configurable). Every attempt is logged. | Should |
| FR-R3 | A repair counts only after it passes the differential run and mutation check again. A repair that regresses previously passing records is rejected. | Should |
| FR-R4 | After N attempts, stop and mark the paragraph UNTESTED with the unresolved diff attached. | Should |

### 6.8 Review (human)

| ID | Requirement | Priority |
|---|---|---|
| FR-H1 | Side-by-side view of COBOL and Python with line-range linking. | Could (static report acceptable) |
| FR-H2 | Evidence card per function (section 9.3). | Could |
| FR-H3 | Accept, edit or reject per function. Edits re-run the differential check on that function. Decisions go to a decision log with timestamp and reviewer name. | Could |
| FR-H4 | SENSITIVE functions cannot be accepted without an explicit sign-off action and a typed reason. | Could |
| FR-H5 | Fallback if time is short: static HTML report plus a decision-log file (`decisions.jsonl`) edited by the CLI. | Must |

### 6.9 Evidence pack

| ID | Requirement | Priority |
|---|---|---|
| FR-E1 | One command regenerates the full pack: HTML report, decision log, run ledger (CSV), provenance manifest. | Must |
| FR-E2 | The report separates "generated" from "tested" results and shows trust labels next to every function. | Must |
| FR-E3 | The report states what each check proves and where uncertainty remains. | Must |

### 6.10 Cross-cutting

| ID | Requirement | Priority |
|---|---|---|
| FR-G1 | Gemini gateway: exponential backoff with jitter on HTTP 429 and 5xx, bounded retries, clear failure state, saved partial ledger on failure. Never an infinite loop. | Must |
| FR-G2 | Response cache keyed by (model ID, prompt hash, config). Replay mode serves from cache with no network. Replayed runs are labelled "prerecorded" in the UI, report and ledger. | Must |
| FR-G3 | A switch forces HTTP 429 to demonstrate bounded retries and the failure state. | Must |
| FR-L1 | Run ledger: every run, retry, failure, model ID, token counts, cost, wall time. Failures stay in. | Must |
| FR-P1 | Provenance manifest: source, licence, commit hash per sample; model ID, prompt hash and attempt number per generated function. | Must |

## 7. System architecture

```
COBOL module + copybooks      Sample input files           Run configuration
(public / self-written)       (fixed-width records)        (model IDs, N, retry limits)
          |                          |                              |
          v                          v                              v
 [1 ANALYZE]  parser -> call graph -> hazard map            (deterministic)
          |
          +--> [2 GENERATE INPUTS] (Gemini) --> validate vs copybook --> frozen, hashed corpus
          |
          +--> [3 TRANSLATE] (Gemini) per paragraph, dependency order --> Python + cobol_rt
                                    ^                                          |
                                    | re-translate / patch                     |
                                    |                                          v
 [4 DIFFERENTIAL RUN] GnuCOBOL (oracle)  vs  Python  (+ B0 on same runner), coverage.py
          |
          +--> [5 MUTATION CHECK] --> [6 CLASSIFY + TRUST LABELS] --> [7 REPAIR LOOP] (Gemini, <= N)
                                                  |
                                                  v
                                    [8 REVIEW] human: accept / edit / reject
                                                  |
                                                  v
                                    [9 EVIDENCE PACK] report, decision log, ledger CSV, provenance

ALWAYS ON: Gemini gateway (backoff, jitter, cache, replay) | Run ledger | Provenance + secrets
```

Legend: Gemini steps (2, 3, 7) produce proposals. Deterministic steps (1, 4, 5, 6, 9) produce every verdict. Step 8 is a human decision.

**Design rule.** No verdict, label or metric is ever produced by a model. Gemini output enters the system only as data to be executed and checked.

## 8. Component specifications

### 8.1 Parser

- Hand-written or library-assisted fixed-format parser for the subset in 5.1. The choice (own parser versus an existing open-source one) is decided in week 1 by a time-boxed spike. Whatever is reused is credited in the README, with licence.
- Output: AST with line numbers, data division tree with PIC, usage, offsets and lengths, paragraph table and `PERFORM` edges.
- Failure behaviour: unsupported verbs are collected and reported. Parsing continues where possible.

### 8.2 Hazard map

Each hazard site records `{id, class, line_start, line_end, paragraph, reason}`.

| Class | Detected when | Typical silent drift |
|---|---|---|
| `ROUNDED` | `ROUNDED` clause or implicit truncation in `COMPUTE`, `DIVIDE`, `MULTIPLY` | Banker's rounding or float error versus away-from-zero |
| `TRUNC` | `MOVE` or arithmetic result into a field with fewer digits or shorter length than the source | Python keeps extra digits; COBOL truncates high-order digits (or low-order for alphanumerics) |
| `SIZE_ERROR` | `ON SIZE ERROR` present or absent where overflow is possible | Overflow handling differs |
| `PACKED` | `COMP-3` fields | Encoding and sign nibble errors |
| `SIGN` | Signed and unsigned `PIC` mixes, `SIGN` clauses, moves signed to unsigned | Sign dropped or flipped |
| `DATE` | Date-like fields (name heuristics, `PIC 9(8)`, `FUNCTION CURRENT-DATE`) and date arithmetic | Calendar handling, 2-digit years |
| `REDEFINES` | `REDEFINES` clauses | Aliased storage |
| `FILE_STATUS` | File status clauses, `AT END`, `INVALID KEY`, missing status checks | Error-path behaviour |
| `STRING` | `STRING`, `UNSTRING`, `INSPECT`, reference modification | Padding and truncation |

For M1 the planted hazards are ground truth, so hazard-detection precision and recall are measurable.

### 8.3 `cobol_rt` (runtime library)

Purpose: be the single target for all COBOL data semantics so Gemini never reimplements them.

| Capability | Behaviour reproduced |
|---|---|
| PIC numeric fields | Digit count, scale (V), sign; values held as `decimal.Decimal` or scaled integers, never `float` |
| Rounding | `ROUNDED` default mode (nearest, ties away from zero) and the other `ROUNDED MODE` options as needed; truncation when `ROUNDED` is absent |
| Size error | `ON SIZE ERROR` triggers and leaves the target unchanged (per GnuCOBOL behaviour); without it, truncation semantic as GnuCOBOL does |
| MOVE semantics | Numeric to numeric alignment and truncation; numeric to alphanumeric; alphanumeric padding and truncation |
| Packed decimal | `COMP-3` encode and decode including sign nibble |
| Record codec | Fixed-width record parse and format from a layout derived from the copybook |
| File I/O | Sequential read, write, status codes, `AT END` |

Testing: a conformance suite generates (operation, operands) cases, runs tiny COBOL programs under GnuCOBOL and the same operations in `cobol_rt`, and requires identical results. `cobol_rt` conformance pass rate is itself reported. Any known deviation is listed in `docs/cobol_rt_limits.md`.

### 8.4 Mutation operators

| Operator | Example |
|---|---|
| Rounding mode swap | away-from-zero to truncate, or to even |
| Off-by-one | `<` to `<=`, loop bound plus or minus one |
| Sign drop | remove negation or absolute-value handling |
| Field width change | PIC digits plus or minus one |
| Condition invert | `IF x` to `IF not x` |
| Constant tweak | numeric literal plus or minus smallest unit |
| Branch removal | delete an `ELSE` arm or a `PERFORM` call |

Mutants that produce identical output on every possible input (equivalent mutants) cannot be fully excluded automatically. The report states this and shows survivors for human triage rather than hiding them.

### 8.5 Trust labels (deterministic rules)

Labels are computed per function from run data. A function may carry SENSITIVE in addition to one of the other three.

| Label | Rule |
|---|---|
| **TESTED** | Parity on all training and held-out records, every COBOL statement of the paragraph executed by the oracle, no surviving mutants in it |
| **PARTIAL** | Parity holds, but some COBOL statements were never executed or some injected faults survived |
| **FAILING** | Outputs differ and the paragraph directly writes a differing field (data-flow suspect, not a proven cause) |
| **UNTESTED** | No evidence, unsupported constructs, or a failing module in which the paragraph is not a direct writer |
| **SENSITIVE** | Function contains a hazard site of class ROUNDED, TRUNC, SIZE_ERROR, SIGN, DATE or FILE_STATUS. Always requires human sign-off |

### 8.6 Gemini gateway

- Single module through which every Gemini call passes. No other code imports the SDK.
- Retry policy: retry on HTTP 429 and 5xx and on network timeouts; exponential backoff with full jitter; defaults `max_attempts=5`, `base_delay=1s`, `max_delay=30s` (configurable). Honour `Retry-After` when present.
- Non-retryable errors (4xx other than 429, schema failures beyond budget) fail fast with a typed error.
- On exhaustion: raise `GeminiUnavailable`, write the partial ledger, show a clear failure state in CLI and UI. The pipeline can resume later, skipping cached calls.
- Cache: key = hash(model ID, system prompt, user prompt, generation config, response schema). Replay mode disables the network entirely.
- Structured output: JSON schema requested through the SDK, and validated again locally.
- Secrets: API key read from environment (`GEMINI_API_KEY`) or a git-ignored `.env`. The key is redacted in logs and never written to the ledger or cache.
- Forced-failure switch: `TWINRUN_FORCE_429=1` returns 429 for every call, for the demo.

### 8.7 Run ledger

CSV (and SQLite or JSONL source) with one row per event.

| Column | Meaning |
|---|---|
| `run_id`, `seq`, `timestamp` | Identity and order |
| `module` | M1, M2 |
| `config` | `B0` or `twinrun` plus settings hash |
| `stage` | analyze, gen_inputs, translate, diff, mutate, repair, review |
| `unit` | Paragraph or function name where relevant |
| `model_id`, `prompt_hash`, `attempt` | Gemini call identity |
| `input_tokens`, `output_tokens`, `cost_usd` | Usage and cost at the pricing recorded in config |
| `latency_ms` | Wall time |
| `status` | ok, retry, failed, cached, replayed |
| `error` | Type and HTTP code if any |

Failures and retries are never filtered out of any reported table.

### 8.8 Baseline B0

A single Gemini prompt ("translate this COBOL program to Python") using the same model, same input files, same token budget and same runner as TwinRun. Its stated limitation: no helper runtime, no targeted tests, no checking loop. B0 is run five times per module with fixed seeds and all runs are reported.

**B1** is B0 plus the same oracle-driven repair loop (no `cobol_rt`). B0 → B1 → TwinRun separates what the loop contributes from what the runtime contributes. Every configuration is judged on the same generated corpus, and each seed is a separate model sample (sampling temperature, seed in the request).

**H1** (manual review time) is measured on one team member and labelled n=1. It is reported as an anecdote, not a statistic.

## 9. Interfaces

### 9.1 CLI (Must)

```
twinrun verify   <module.cbl> --candidate <file.py>         # THE HARNESS: any candidate, no model
twinrun analyze  <module.cbl> --copybooks <dir>            # analysis.json + hazard map
twinrun gen-inputs <module> --seed <file>                   # frozen corpus
twinrun translate <module>                                  # python + cobol_rt calls
twinrun diff <module>                                       # differential run + coverage
twinrun mutate <module>                                     # mutation score
twinrun repair <module> --max-attempts N                    # bounded repair loop
twinrun run <module>                                        # full pipeline
twinrun baseline <module>                                   # B0 on same runner
twinrun report <module>                                     # regenerate evidence pack
make eval                                                   # all modules, all configs, 5 runs each
make demo                                                   # offline B0 vs TwinRun on recorded M1 outputs
```

All commands accept `--replay` (cache only, no network) and the config file path.

### 9.2 Web review UI (Could, static report is the fallback)

FastAPI backend (Python) and a Next.js front end in `web/`. Screens:

1. **Upload**: COBOL file, copybooks, seed inputs. Validation errors shown inline (non-COBOL file, missing copybook, malformed records).
2. **Analysis**: hazard map over the source, unsupported verbs list.
3. **Run**: progress per stage, live ledger, retry and failure states, "REPLAYED (prerecorded)" banner when applicable.
4. **Review**: COBOL left, Python right, function list with trust labels, evidence card, accept, edit or reject.
5. **Evidence pack**: download report, ledger CSV, decision log, provenance manifest.

### 9.3 Evidence card (per function)

- Function name, COBOL line range, Python line range.
- Trust label and SENSITIVE flag, with the rule that produced it.
- Parity: records exercising the function, identical, differing.
- First differing record with expected versus actual field values.
- Branch coverage for this function; surviving mutants with line numbers.
- Gemini details: model ID, prompt hash, attempts, assumptions the model stated.
- Plain-English explanation with line references.
- Status: generated, tested, accepted, edited, rejected, with reviewer and time.

### 9.4 Output artefacts

```
out/<module>/<run_id>/
  analysis.json        hazard map, call graph, unsupported verbs
  corpus/              frozen inputs + corpus.sha256
  translation/         python module, cobol_rt version, per-function metadata
  diff/                oracle outputs, python outputs, diff.json, coverage.xml
  mutation/            mutants, results.json
  decisions.jsonl      accept / edit / reject log
  ledger.csv
  provenance.json
  report.html
```

## 10. Gemini usage

Exact model IDs are configuration, checked in Google AI Studio for availability and free-tier limits before development and before the final sprint. The ID is logged on every call. Gemini through the API is a product component, not only a coding aid.

| Feature | Gemini's job | Model tier | Structured output |
|---|---|---|---|
| Translation | Paragraph to Python using `cobol_rt` | Flash-class | JSON: `python`, `source_lines`, `assumptions` |
| Test-input generation | Hazard site to boundary and trap records | Flash-class | JSON records, schema-checked against the copybook |
| Repair | Failing record, COBOL lines, diff to a patch | Pro-class if the free tier allows, else Flash-class | JSON: `patch`, `rationale` |
| Explanation | Plain-English note per function with line refs | Flash-class | JSON: `summary`, `line_refs` |

What Gemini is not used for: verdicts, trust labels, metrics, deciding whether a repair succeeded.

## 11. Non-functional requirements

### 11.1 Security and privacy

| Requirement | Detail |
|---|---|
| Credentials | Key only in local env or git-ignored `.env`. Excluded from repo, logs, cache, ledger and demo recordings. Pre-commit secret scan. We never ask anyone for a key. |
| What is sent | Only self-written, synthetic or permissively licensed code. Free-tier requests may be used by Google to improve products, so nothing confidential is sent. The README says this. |
| Sandboxing | Generated Python is executed in a subprocess with timeout, memory limit and no network, ideally inside the Docker container. Generated code is untrusted. |
| Provenance | Every sample records source URL, licence and commit hash. Every generated function records model ID, prompt hash and attempt. |
| Licences | CardDemo files keep their Apache-2.0 notices. Third-party libraries are listed with licences. |
| Human approval | SENSITIVE functions cannot be accepted without sign-off. Output is labelled generated or tested everywhere. |

### 11.2 Reliability

- Bounded retries with exponential backoff and jitter. After the limit, a clear failure state and a saved partial ledger.
- Pipeline resumable from cache. Deterministic stages are idempotent.
- Timeouts on every external process (GnuCOBOL compile, COBOL run, Python run, mutants).

### 11.3 Reproducibility

- Docker image pins GnuCOBOL and Python versions.
- Fixed seeds for generation and mutation sampling. Corpus frozen and hashed per run.
- Response cache committed for the demo modules so judges can replay without a key.
- `make eval` regenerates every table in the README.

### 11.4 Performance (goals)

- Analyze plus diff on a 300-line module: under 1 minute excluding Gemini latency.
- Full pipeline on M1 within a stated cost and time budget recorded in the ledger (number set after first measured run, not guessed).

### 11.5 Accessibility and usability

- Review UI usable by keyboard, with colour not the only carrier of trust labels (text label plus icon).

## 12. Evaluation plan

### 12.1 Modules

| ID | Module | Purpose |
|---|---|---|
| M1 | Self-written batch program of roughly 300 lines (interest and statement run) with hazards planted on purpose | Ground truth for hazard detection; controlled difficulty |
| M2 | One batch program from AWS CardDemo (Apache-2.0), VSAM converted to sequential files, declared as a simplification | Realism check on code we did not write |

Source, licence and commit hash for both go in the provenance manifest. Licence for M1: our own, stated in the README.

### 12.2 Configurations

| Config | Description |
|---|---|
| B0 | One-shot Gemini translation, no `cobol_rt`, no targeted tests, no loop. Same model, inputs, token budget |
| TwinRun | Full pipeline with the repair loop on |
| B1 | B0 plus the oracle-driven repair loop, no `cobol_rt` |
| TwinRun-no-repair | Ablation: pipeline without repair, to show the repair loop's contribution (Should) |
| H1 | Manual review time on one team member, n=1 |

### 12.3 Protocol

- Five runs per configuration per module with fixed seeds.
- Every run, retry and failure written to the ledger. We report the worst run next to the best, plus the median.
- Same module, same input files, same corpus (seed plus generated), same runner for B0 and TwinRun.
- Corpus for B0 and TwinRun is identical, so B0 is not disadvantaged by missing edge records. The comparison isolates the translation and checking approach.
- One command (`make eval`) reproduces the tables.

### 12.4 Metrics

| Metric | How measured | Why | B0 | TwinRun |
|---|---|---|---|---|
| Output parity | Identical records / total records over seed plus generated corpus | Core correctness claim | measure | measure |
| Divergences by hazard class | Diff count grouped by ROUNDED, TRUNC, PACKED, DATE, SIGN | Shows which traps B0 falls into | measure | measure |
| Mutation score | Injected faults caught / injected | Strength of the safety net | n/a | measure |
| COBOL statement coverage | GnuCOBOL trace of the oracle under the corpus | How much of the original program was exercised (same for every config) | measure | measure |
| Held-out parity | Identical records on held-out records only | Detects repairs that special-case visible records | measure | measure |
| Manual fixes | Edits a reviewer makes before parity is reached | Reviewer effort | measure | measure |
| Functions needing manual inspection | Count of functions labelled other than TESTED, plus all SENSITIVE | Reviewer effort | n/a | measure |
| Repair attempts | Count per paragraph, from ledger | Cost of reaching parity | n/a | measure |
| Tokens, cost, time | Per module, from ledger | Operational value | measure | measure |
| `cobol_rt` conformance | Cases passing versus GnuCOBOL | Trust in the runtime | n/a | measure |

"measure" means the number comes from the run, not from this document.

### 12.5 Reporting rules

- Report all runs including failures, retries and API errors.
- State required manual fixes and known failure cases.
- If B0 already reaches full parity on a module, say so and say the module was too easy.
- Label n=1 results. Do not generalise from two modules.
- Explain how the simplified setup differs from a real migration.

## 13. Error handling and failure states

| Situation | Behaviour |
|---|---|
| Non-COBOL file uploaded | Rejected at analyze with "not recognisable fixed-format COBOL: <reason>". No Gemini call made |
| Missing copybook | Named in the error with the `COPY` line; analysis stops |
| Unsupported verb | Listed in analysis; paragraph marked UNTESTED; never guessed |
| Malformed input record | Rejected by layout validation with record number and field |
| HTTP 429 or 5xx | Backoff with jitter, bounded retries, each retry in ledger |
| Retries exhausted | `GeminiUnavailable`; clear UI and CLI message; partial ledger saved; run resumable |
| Invalid or schema-violating Gemini output | Counted as an attempt; retried within budget; then failure recorded for that paragraph |
| GnuCOBOL missing or compile error | Clear environment error with install hint; compile errors shown verbatim |
| Python translation crashes or hangs | Recorded as a run result with traceback; timeout enforced; function UNTESTED |
| Repair makes things worse | Rejected; prior best retained |
| No network, cache present | Replay mode offered and labelled "prerecorded" |

## 14. Demo plan (3–5 minutes plus Q&A)

1. State the problem with the 0.13 versus 0.12 example, run live in one command.
2. Upload M1. Show analysis and hazard map.
3. Run the pipeline with live Gemini. Show translation, differential run, parity, coverage and mutation score.
4. Show B0 failing on the same corpus, with divergences grouped by hazard class and traced to COBOL lines.
5. Show one repair attempt succeeding and one function remaining UNTESTED with its diff.
6. Review: accept a TESTED function, reject or edit one, and show SENSITIVE sign-off.
7. Failure handling: upload a non-COBOL file, then remove a copybook, then set `TWINRUN_FORCE_429=1` and show bounded retries then a clear failure state.
8. Show the evidence pack and run ledger including failures.
9. Close with limits: GnuCOBOL is not IBM z/OS, sequential files replace VSAM, parity is not equivalence.

Any prerecorded segment is labelled. We state how the simplified tests differ from a real migration.

## 15. Repository and deliverables

### 15.1 Layout

```
twinrun/
  README.md              setup, samples + licences, where Gemini is used and which model
  PRD.md                 this document
  LICENSE
  Dockerfile  Makefile  pyproject.toml  .env.example  .gitignore
  config/                models, retry limits, pricing, N
  src/twinrun/
    analyze/             parser, callgraph, hazards
    gemini/              gateway, cache, prompts, schemas
    translate/  geninputs/  repair/
    run/                 cobol runner, python runner, diff, coverage
    mutate/  trust/  ledger/  provenance/  report/
    cli.py  api.py
  cobol_rt/              runtime library + conformance tests
  samples/
    m1_interest/         self-written, with planted-hazards manifest
    m2_carddemo/         Apache-2.0 sample, NOTICE, commit hash, conversion notes
  eval/                  corpora, scripts, results/ (all runs, incl. failures)
  tests/
  docs/                  limitations, cobol_rt limits, pilot plan
  web/                   Next.js review UI and landing page (the real front end)
```

### 15.2 Language decision: Python core, no Rust

The backend stays in Python (FastAPI). Rust was considered for speed and rejected for v1:

- Run time is dominated by Gemini calls (seconds each) and by GnuCOBOL and generated-Python subprocesses. A Rust harness would only launch them.
- The record-by-record diff over thousands of records takes milliseconds in Python.
- `cobol_rt` is a Python library the generated code imports, so the pipeline is Python end to end.
- Time to finals is short and the team's fastest path is Python.

Revisit only if profiling shows a hot spot (most likely mutation runs with many mutants). Then replace that one function with a Rust extension (PyO3), not the whole backend.

### 15.3 Brief compliance matrix


| Brief requirement | Where satisfied |
|---|---|
| One working modernization workflow on a real legacy module | M1 through the full pipeline; M2 (CardDemo) currently fails closed at the analyzer, see `eval/results/README.md` (sections 7, 12) |
| Bottleneck substantiated | Section 2.3 citations plus measured B0 divergences |
| Gemini inside the product | Section 10; models per feature in README |
| Executable checks and source traceability | Differential run, coverage, mutation; line ranges on every function (6.3, 6.4, 6.5) |
| Explain what each check proves and uncertainty | Evidence card and report (9.3, FR-E3) |
| User review of each change | Review UI or static report plus decision log (6.8) |
| Mark unverified and security-sensitive logic | Trust labels, SENSITIVE sign-off (8.5) |
| Fair baseline | B0 same model, inputs, budget, runner; B1 n=1 (8.8, 12) |
| Correctness with time, tokens and cost per module | Ledger (8.7) |
| README, licences, model per feature | 15.1 |
| Reproducible evaluation, all runs including failures | `make eval`, 12.3, 12.5 |
| Demo with invalid-input and API-failure handling | Section 14, 13 |
| Retry, backoff, clear failure state on 429 | 8.6, FR-G1, FR-G3 |
| Protected credentials, no confidential inputs | 11.1 |
| Pilot outline for a larger public codebase | Section 17 |

## 16. Plan to finals

Status on 12 December 2026: the pipeline, sandbox, gateway, analyzer, `cobol_rt`, API and review UI exist (branch `twinrun-completion`, merged), and the review fixes are on `fix/review-findings`. Remaining:

| Window | Milestone | Exit criterion |
|---|---|---|
| 12–14 Dec | Live `make eval` on M1 with the generated corpus: B0, B1, TwinRun, no-repair × 5 samples | Table with held-out parity per config, all runs retained |
| 14–18 Dec | M2: extend `cobol_rt` (BINARY/COMP, group REDEFINES) only as far as CBCUS01C needs; re-run B0 with the 180 s timeout; measure `--model-inputs` coverage gain | M2 numbers, even if negative |
| 18–22 Dec | Practitioner feedback (one engineer), demo script around `make demo` plus a live run, slides from the measured table | Script rehearsed once |
| 22–25 Dec | Hardening, README and evidence pack polish, freeze the cache for replay | `make eval --replay` reproduces tables offline |
| 25–27 Dec | Re-check model IDs and limits, final runs, record labelled backup demo, rehearse twice | Demo runs offline from cache |

Build order if time runs short, from the Round 1 plan:

- **Must:** GnuCOBOL runner, `cobol_rt`, translator, differential harness, run ledger, README and evaluation script, baseline B0.
- **Should:** hazard-guided input generation, repair loop, mutation score, trust labels.
- **Could:** review UI with accept, edit and reject. Fallback is a generated static report plus a decision-log file.
- **Not now:** service decomposition, Cloud Run, full CardDemo migration.

Suggested ownership (confirm with the team): one member on analyzer and hazard map, one on `cobol_rt`, differential harness and evaluation, one on Gemini gateway, translator, repair and the review surface. Everyone writes tests for their own part.

## 17. Pilot on a larger public codebase

| Item | Plan |
|---|---|
| Target | Batch programs of AWS CardDemo (Apache-2.0), one module at a time, same pipeline |
| Tooling | GnuCOBOL and the runner in a container. A CI job runs the evaluation per program and publishes the evidence pack |
| Integration effort | VSAM to sequential export adapters, wider copybook coverage, a review queue so engineers triage by trust label. Effort estimated from per-module ledger data, not guessed |
| Data residency | Move from the free-tier API to Vertex AI in the customer's own Google Cloud project, pinned to a chosen region, so source code stays in that region. Pricing rechecked before the pilot |
| Beyond translation | Call-graph and data-access analysis could propose service boundaries. Roadmap only, not in the demo |

## 18. Risks and mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | Free-tier rate limits or model availability change | High | High | Configurable model IDs, cache and replay, bounded retries, recheck in AI Studio before final sprint |
| R2 | Parser scope creep on real COBOL (M2) | High | Medium | Time-boxed spike, stated subset, unsupported verbs listed, pick the simplest CardDemo batch program |
| R3 | `cobol_rt` deviates from GnuCOBOL in edge cases | Medium | High | Conformance suite against GnuCOBOL, documented limits, claims bounded to tested inputs |
| R4 | B0 already reaches full parity on M1 (module too easy) | Medium | Medium | Plant harder hazards; report honestly; M2 as second data point |
| R5 | Mutation testing too slow or noisy | Medium | Low | Cap mutants per function with seeded sampling; report cap |
| R6 | Repair loop overfits to failing records | Medium | Medium | Require no regression on previously passing records; keep full corpus in the loop |
| R7 | Review UI not finished | Medium | Low | Static report plus decision-log fallback is already acceptable |
| R8 | Team capacity (3 people, about 20 days) | Medium | High | Strict build order; cut Could items first |
| R9 | Accidentally sending non-public code or leaking a key | Low | High | Pre-commit secret scan, sample allow-list, only `samples/` is ever sent |
| R10 | Generated code executes harmful operations | Low | Medium | Subprocess sandbox, no network, timeouts, container |
| R11 | Overclaiming correctness in the demo | Low | High | Fixed wording: "parity on tested inputs"; limits slide; no "certified" or "equivalent" language |

## 19. Open questions

1. Parser: build our own subset parser or adapt an open-source one? Decide after the week-1 spike.
2. Which CardDemo batch program is simplest to convert to sequential I/O? Pick by 14 December.
3. Which Gemini model IDs are available on the team's free tier today, and what are the limits? Check in AI Studio and record in `config/`.
4. Is the review UI (FastAPI) or the static report plus CLI decision log the committed plan? Decide by 18 December based on progress.
5. Can we get practitioner feedback (even one engineer or a college faculty contact with COBOL experience) before finals to support the bottleneck claim?
6. Repository visibility: public from the start, as the brief asks for an accessible repository.
7. Licence for the TwinRun code (suggest Apache-2.0 or MIT, compatible with CardDemo).

## 20. Success criteria

Mapped to the organiser's indicators (final judging rules are for the organiser to confirm).

| Indicator | Evidence we will show |
|---|---|
| Functional, checked output | End-to-end run on M1 and M2 with an evidence pack, reproducible by `make eval` |
| Technical improvement | Parity, divergences by hazard class, mutation score and coverage against B0 on identical conditions, including failures |
| User and operational value | Cost, time, tokens per module from the ledger; reviewer effort in functions inspected and manual fixes; B1 n=1; pilot outline |
| Safe and reliable operation | Provenance, protected key, labelled uncertainty, human approval for SENSITIVE, bounded retries and clear failure state |

## 21. Glossary

| Term | Meaning |
|---|---|
| Oracle | The original COBOL program compiled with GnuCOBOL, treated as the reference behaviour for tested inputs |
| Parity | Identical output records on the tested corpus. Not proof of equivalence |
| Hazard map | Static list of lines where COBOL and Python semantics are known to diverge |
| Corpus | Seed records plus generated edge records, frozen and hashed per run |
| Paragraph | A named block in the COBOL PROCEDURE DIVISION, the unit of translation |
| `cobol_rt` | Python runtime library reproducing COBOL data semantics |
| Mutation score | Share of injected faults the corpus detects |
| B0 | Baseline: one-shot Gemini translation on the same runner |
| Ledger | Append-only record of every run, retry, failure, token count and cost |
| SENSITIVE | Flag on functions touching money rounding, dates, signs or error paths; always needs human sign-off |
| VSAM, CICS | IBM mainframe storage and transaction systems; out of scope at runtime |

## 22. References

- IBM Research, *Automated Testing of COBOL to Java Transformation*, arXiv 2504.10548 (FSE 2025 industry track).
- IBM Research, *Quality Evaluation of COBOL to Java Code Transformation*, arXiv 2507.23356.
- AWS Open Source Blog, *Introducing Open Source AWS CardDemo* (Apache-2.0).
- Google AI for Developers, Gemini API rate limits (ai.google.dev/gemini-api/docs/rate-limits).
- CODERED'26 PS 01 brief: Verified AI Modernization of Legacy Code.

*Prior-work and pricing claims here should be re-verified against the cited sources before they are repeated in the README or the demo.*
