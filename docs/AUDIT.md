# TwinRun plan audit (12 Dec 2026)

Audit of `PRD.md` v0.1 and the Round 1 deck. 16 days to finals. As of today there is no backend code, the web UI runs on mock data and GnuCOBOL is not installed on this machine.

---

## 1. The core question: why use an LLM to convert at all?

### Why not a deterministic transpiler or interpreter?

- **An interpreter is not a migration.** GnuCOBOL already runs COBOL off the mainframe. If the only goal is "run it somewhere else", you're done and no Python is needed. Teams migrate so that Python developers can read, change and extend the code.
- **Rule-based transpilers do exist** (commercial COBOL-to-Java/.NET tools). They are exact for the subset they support, but their output is "COBOL written in Python syntax": global mutable storage, paragraphs as functions that fall through into each other, emulated GO TO, every field wrapped in an emulation object. It is correct, nobody wants to maintain it, and building one takes years per dialect.
- **LLMs write readable, restructured code and cope with messy dialects, but they are unreliable.** That trade-off is the whole reason the product exists.

### The answer that removes the confusion: the product is the verifier, not the converter

TwinRun should not care who wrote the Python. Gemini, a one-shot prompt, a rule-based transpiler or a human all produce a candidate, and TwinRun tells you where that candidate matches the original and where it does not. Gemini is the default translator because the track requires it and because it writes readable code. The verification works the same whatever the source.

That one change in framing makes B0 just another candidate, makes human edits re-verifiable for free, and turns the question "why not a transpiler?" into "you can plug one in."

### A useful hybrid (do this)

Split the work by what each tool is good at:

| Part of the program | Who does it | Why |
|---|---|---|
| DATA DIVISION and copybooks → record layouts, field types, codecs | **Deterministic code generator, no LLM** | It's mechanical and exact, an LLM gains nothing here, and it's where byte-level errors would come from |
| Numeric and MOVE semantics | **`cobol_rt` library, no LLM** | Removes whole classes of error by construction |
| PROCEDURE DIVISION logic → readable Python | **Gemini** | The only part where restructuring and readability matter |

The PRD already hints at this ("layout derived from the copybook"). Make it explicit and put it on the pitch slide.

---

## 2. Your second point is correct: hazard-targeted tests miss what we didn't think of

If Gemini only writes inputs for the hazards we listed, the test set can only find bugs we already predicted. That is a real flaw in the plan as written. The fix comes from what we already have:

**We have an executable oracle, so we don't need to predict divergences.** Any input where COBOL and Python disagree is a bug, whatever caused it. The job of test generation is to **exercise as much of the COBOL program as possible**, not to guess where Python will differ.

The revised corpus, with the most important layer first:

1. **Boundary generation from the copybook (deterministic, no LLM, Must).** For every PIC field: zero, minimum, maximum, maximum ± 1 unit, negative zero, all nines, spaces in a numeric field, low-values. Combine them with pairwise selection. The PRD lists this as a "fallback" (FR-T5). Make it the primary layer.
2. **Property-based fuzzing from the layout (Hypothesis, Must).** Random valid records shaped by the PIC clauses. This layer finds the unknown unknowns.
3. **Coverage-guided Gemini inputs (Should).** Measure which COBOL paragraphs and branches the corpus has not reached, then give Gemini the uncovered lines and ask for records that reach them. This is where an LLM beats a fuzzer: reaching "account type P, overdrawn, with a penalty date in a leap year" takes correlated field values that random generation rarely hits.
4. **Hazard-targeted inputs (Could).** Still useful as a final pass, but they are no longer the whole strategy.

### Bug in the PRD: coverage is measured on the wrong program

FR-D4 measures branch coverage on the **Python translation** with coverage.py. That is circular: if Gemini drops a branch, the Python never had it, and coverage still reads 100%. **Coverage must be measured on the COBOL oracle.** GnuCOBOL can trace executed paragraphs and statements (`-ftrace` / `-ftraceall` with `COB_SET_TRACE`; check the exact flags on the pinned version in week 1). Python coverage is still useful as a secondary signal for dead code the LLM invented.

---

## 3. Findings

### A. Wrong or weak (fix these)

| # | Issue | Why it matters | Fix |
|---|---|---|---|
| A1 | Coverage is measured on the Python (FR-D4, trust rule "all branches reached") | Circular: it can't detect missing logic | COBOL-side coverage from the GnuCOBOL trace. Trust labels use it |
| A2 | Test generation is hazard-led, and the deterministic generator is only a fallback | Only finds predicted bugs | Corpus layers in section 2. Deterministic and fuzz layers are Must |
| A3 | The headline example (ROUNDED, 0.13 vs 0.12) | Verified true, but it is the best-known COBOL trap. Gemini will likely use `Decimal` with `ROUND_HALF_UP` when asked, and a judge can say "Gemini gets that right" | Pick the demo example from **failures B0 actually makes**. Stronger candidates: `ADD 1 TO CTR` with `PIC 999` at 999 (COBOL wraps to 000, Python gives 1000); COMPUTE without ROUNDED truncating; intermediate precision in division; a signed value moved to an unsigned field; PIC X padding and truncation |
| A4 | B0 is measured late (14–18 Dec) | If one-shot Gemini already reaches parity on M1, the pitch collapses, and you find out with a week left | **Run B0 first** (see section 6, day 1). Every other decision depends on that number |
| A5 | The baseline is a straw man: B0 has no runtime and no loop, TwinRun has both | Judges will ask "what if Gemini had the oracle and a retry loop?" | Add **B1 = one-shot plus repair loop, no `cobol_rt`**. B0 → B1 → TwinRun isolates what the loop adds and what `cobol_rt` adds. Rename the PRD's B1 (manual review time) to **H1** |
| A6 | Repair sees the failing records and can overfit (for example `if amount == 5: fee = 0.13`) | "No regression" (R6) doesn't catch special-casing | **Held-out split**: repair sees failures from the training split only. The verdict comes from a held-out split plus fresh fuzz records generated after the repair |
| A7 | Translation goes one paragraph at a time in call-graph order | A lot of orchestration for 300–1500-line programs that fit easily in one Gemini context. Paragraphs share global WORKING-STORAGE, so a per-paragraph call doesn't isolate anything. It also produces COBOL-shaped Python, which throws away the readability argument | Translate **the whole program in one call**, with structured output mapping each Python function to its COBOL line range. Use per-function calls only in **repair** |
| A8 | Per-function verdicts, but only final output files are diffed | A record diff doesn't tell you which function is wrong | **Trace alignment**: log paragraph entry on both sides (GnuCOBOL trace, plus a decorator on the Python functions). For the first differing record, the first point where the two traces diverge names the suspect function. Cheap, and it is real localisation |
| A9 | The SENSITIVE label fires on any money, sign, date or file-status hazard | In a banking batch program that is nearly every function, so the label means nothing | Drop SENSITIVE as a label. Show the hazard sites on the evidence card. Require sign-off only for functions with a hazard site that is **not** covered by a passing boundary test |
| A10 | `cobol_rt` scope: every rounding mode, size errors, MOVE, COMP-3, codec, file I/O, status codes | The biggest engineering risk and the biggest source of value | Implement exactly what M1 and M2 use. Watch **COMPUTE intermediate precision** (especially division): that is the hard part, not ROUNDED. Keep the GnuCOBOL conformance suite, because it is cheap and it is the proof |
| A11 | Frontend built first, backend not started | Priority inversion. The PRD marks the UI as "Could" | Freeze the UI. Define `evidence.json` as the contract and point the UI at real output in the last week |
| A12 | Timeline already slipped: the 8–10 Dec exit (M1 running under GnuCOBOL) is not met | | Use the revised plan in section 6 |

### B. Unnecessary (cut or demote)

| Item | Verdict | Reason |
|---|---|---|
| Full hand-written COBOL parser and AST | **Cut** | You need: (1) a copybook/DATA DIVISION parser, which is required for codecs and the boundary generator; (2) a token scan of the PROCEDURE DIVISION for paragraph names, verbs, PERFORM targets and unsupported verbs. Use `cobc -fsyntax-only` to reject non-COBOL input and get real compiler errors for free |
| Call graph for translation ordering | **Cut** | Not needed with whole-program translation. Keep a simple PERFORM edge list for the UI |
| Hazard-detection precision/recall on planted hazards | **Cut** | You plant the hazards and you write the detector, so you are grading your own work. Judges will discount it |
| Mutation testing | **Demote to Could, capped** | "Would we notice if the code were wrong?" is the right question, but COBOL-side coverage plus fuzzing covers most of it for far less work. If built: about 7 AST operators, at most 50 mutants per module |
| SENSITIVE sign-off with a typed reason | **Simplify** | See A9 |
| Ledger as CSV plus SQLite plus JSONL | **Simplify** | JSONL only, exported to CSV by `make eval` |
| Rust section (15.2) | **Delete from the PRD** | A non-decision taking up space. Also, section number 15.2 is used twice |
| Per-function plain-English explanations | **Could** | Cheap, but not evidence |
| Five runs per config | **Keep, but 3 is fine** if free-tier quota is tight. Report all of them |

### C. Keep as written (these are good)

- **The design rule "no verdict ever comes from a model."** It is the strongest idea in the plan.
- GnuCOBOL as the oracle, with claims limited to "parity on tested inputs".
- `cobol_rt` plus a static check that rejects `float` and `round()` in generated code.
- The Gemini gateway: backoff, cache, replay, forced-429 switch. The brief requires these, and they are cheap.
- The ledger with failures included, honest reporting rules, provenance.
- Human accept/edit/reject with re-verification on edit.

---

## 4. Harness or orchestration layer? Build a harness, with a thin loop on top

- **Harness** = the deterministic verification machinery: compile and run the oracle, run a candidate, generate and freeze the corpus, diff, measure coverage, align traces, label, report. It doesn't know or care where the Python came from.
- **Orchestration** = the code that sequences Gemini calls (translate → verify → repair → verify ...).

Recommendation: **the harness is the product. Orchestration is about 150 lines of plain Python on top of it.**

```
twinrun verify  <prog.cbl> <candidate.py> --corpus <dir>   # the core: works on ANY candidate
twinrun corpus  <prog.cbl>                                 # boundary + fuzz + (Gemini) coverage-guided
twinrun translate <prog.cbl>                               # Gemini → candidate.py   (orchestration)
twinrun repair  <prog.cbl> <candidate.py> --max N          # loop calling verify      (orchestration)
twinrun eval                                               # B0, B1, TwinRun through the same verify
```

Why this split:

- **B0, B1, TwinRun and human edits all go through the same `verify`**, so the baseline is fair by construction.
- The pitch "it works with any translator" becomes literally true. You can demo a hand-edited file or a different model.
- It's the part a team would actually pay for (CI gate on a modernization PR), and it's where the moat is. The orchestration is commodity.
- **Don't build an agent framework** (no LangChain, no autonomous agent with tools). A bounded `for attempt in range(N)` loop is easier to evaluate, cheaper on free-tier quota, and easier to explain. If you want an "agentic" line for the roadmap: the harness functions can be exposed as tools or an MCP server so any coding agent can verify its own COBOL translation. Roadmap only.

---

## 5. How to pitch it

**Don't pitch "a cheap AI COBOL-to-Python converter."** You're right that any frontier LLM converts COBOL directly, so on its own that is a commodity with no defensible value.

**Pitch the trust gap:**

> Translating COBOL with AI now takes seconds. Knowing whether the translation is right still takes an expert days, because the output compiles, looks plausible, and is silently wrong on a few records in a million. TwinRun runs the original and the translation side by side on data built to stress the program, and tells the reviewer, function by function, what has been shown to match and what still needs a human.

### Answering "big LLMs can convert COBOL directly, so why all these steps?"

> Yes, and we measured it. One-shot Gemini produced code that compiled and matched on X% of records. The other Y records were wrong in ways you can't see by reading the code: [the real example]. Without running both programs you don't know *which* records or *which* functions. Each step exists for one reason:
> 1. **Oracle diff**: find out *whether* it's wrong.
> 2. **Generated corpus with COBOL-side coverage**: make sure we actually *exercised* the program, not just the happy path.
> 3. **Trace alignment**: find out *where* it's wrong.
> 4. **Repair loop, checked on held-out data**: fix it without a human, and without overfitting.
> 5. **`cobol_rt`**: stop whole classes of error from happening at all.
> 6. **Trust labels**: send the reviewer only to the functions that need them.

The X and Y numbers **must come from your own B0 run**. That number is the pitch, which is why B0 moves to day 1.

### Slide skeleton (3–5 minutes)

1. **The trap** (live): one real B0 divergence, one command, COBOL vs Python output side by side.
2. **"Translation is solved, trust isn't."** The gap: watsonx Code Assistant for Z and AWS Transform translate. The checking step is still manual.
3. **How it works**: one diagram with a deterministic data layer, Gemini for logic, the oracle diff, and the corpus with coverage.
4. **Results table**: B0 vs B1 vs TwinRun on parity, COBOL coverage, divergences by class, tokens, cost and time, worst run included.
5. **Live review**: a function goes from FAILING to repaired to VERIFIED, and a human accepts it.
6. **Failure handling**: bad input, forced 429.
7. **Limits and roadmap**: GnuCOBOL is not z/OS, no VSAM/CICS, parity is not equivalence. Next: CI gate, any translator, CardDemo at scale.

---

## 6. Revised plan to finals (12–27 Dec)

| Window | Deliverable | Exit criterion |
|---|---|---|
| **12–13 Dec** | Docker with GnuCOBOL. Write M1 (about 300 lines, include the PIC 999 wrap, truncation, signed→unsigned moves and a division). **B0 spike:** one Gemini prompt, run 3×, diff the outputs by hand-written script against GnuCOBOL on 50 seed records | **A B0 parity number exists.** If B0 is 100%: make M1 harder or move to M2 first, before building anything else |
| 13–16 Dec | Copybook parser → layouts, codec, boundary generator. Hypothesis fuzzer. `verify` (run both, diff record by record, COBOL trace coverage). Gemini gateway with cache and 429 | `twinrun verify` works on the B0 candidate end to end |
| 16–19 Dec | `cobol_rt` (only the operations M1 uses) plus the conformance suite. Whole-program translation with line mapping and the static float/round check. Ledger | TwinRun (no repair) vs B0 numbers on M1 |
| 19–22 Dec | Repair loop with held-out split. B1 config. Trace alignment. Trust labels. Coverage-guided Gemini inputs. Start M2 (simplest CardDemo batch program) | `make eval` produces the B0/B1/TwinRun table on M1 |
| 22–25 Dec | `evidence.json`, static HTML report, decision log. Wire the existing Next.js UI to real `evidence.json`. M2 through the pipeline | UI shows a real run. M2 numbers, even if bad |
| 25–27 Dec | Re-check model IDs and limits. Final eval runs, freeze the cache, record a labelled backup demo, rehearse twice | Demo runs offline from cache |

**Cut order if behind:** mutation → coverage-guided Gemini inputs → M2 → web UI (fall back to the static report). Never cut: B0, `verify`, the deterministic corpus, COBOL-side coverage, the ledger, 429 handling.

---

## 7. PRD edits this implies

- §1: replace "three ideas" with the verifier-first framing, and the deterministic data layer / Gemini logic split.
- §2.2: swap the example for a measured B0 failure.
- §6.1: replace the parser with a copybook parser, a PROCEDURE token scan and `cobc -fsyntax-only`.
- §6.2: reorder to boundary (Must), fuzz (Must), coverage-guided Gemini (Should), hazard (Could). Add the held-out split.
- §6.3: whole-program translation. Per-function only in repair.
- §6.4: FR-D4 measures coverage on COBOL (GnuCOBOL trace). Add trace alignment.
- §6.5: mutation → Could, capped.
- §8.5: labels VERIFIED / PARTIAL / FAILING / UNTESTED. Hazards shown on the card. Sign-off only for uncovered hazards.
- §8.8 and §12.2: add B1 (loop, no `cobol_rt`). Rename manual review time to H1.
- §9.1: CLI centred on `verify`.
- §12.4: drop hazard precision/recall. Add COBOL coverage.
- §15.2 (Rust): delete. Fix the duplicate section number.
- §16: replace with section 6 above.
