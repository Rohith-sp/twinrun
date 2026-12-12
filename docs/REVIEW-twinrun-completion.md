# Review: branch `twinrun-completion` (8060794)

Reviewed 12 Dec 2026 against `main` (7b5293f). Six commits: two by Rohith Kumar L (sandbox, gateway) and four by "TwinRun Agent" (pipeline, API, UI wiring, eval), written about 14 minutes apart. About 3.4k lines of backend Python and 147 tests.

## Verdict

**The engineering is strong. The evidence doesn't prove the pitch yet, but the code can, with one change.**

- I ran the suite: `147 tests OK, 7 skipped` (the Docker tests skip unless opted in).
- The good parts are good: the sandbox, the fail-closed analyzer, a gateway with cache/replay/429 handling, decisions bound to evidence hashes, and honest reporting of failures.
- The headline eval result is **M1: B0 = 100% parity**, so the baseline already "wins". The branch reports this honestly.
- **That 100% is an artefact of an 8-record corpus.** I ran the branch's own saved B0 and TwinRun translations against 10 boundary records using the branch's own pipeline and GnuCOBOL image:

```
== B0:      matched 8/10   parity=False
  rec 2: cobol ='000012NEGTINYIA+000.00-00000.010000020260102'
         python='000012NEGTINYIA-000.00-00000.010000020260102'     <- negative zero printed as "-000.00"
  rec 5: cobol ='000015DATEMAX D+151.84+12496.841518400000000'
         python='000015DATEMAX D+151.84+12496.8415184100000000'    <- 99999999+1: COBOL truncates to 00000000,
                                                                     Python writes 9 digits; record grows to 45 bytes
== twinrun: matched 10/10  parity=True
```

Reproduce with `make demo` (it needs the `twinrun-runtime:local` image: `make image`). The fixes are on branch `fix/review-findings`.

**This is the demo.** B0 reads well and passes every test the team wrote, yet it is wrong on inputs nobody thought to write. TwinRun's `cobol_rt` translation gets both cases right. It confirms the two claims that matter: `cobol_rt` has real value, and test generation is what decides whether you find out.

---

## Must fix before finals

### 1. The corpus is 8 hand-picked records, and `make eval` never generates more
- `evaluation.py:149` calls `pipeline.run(...)` without `generate_inputs=True`, so every eval run uses the 8 seeds in `samples/m1_interest/inputs/input.dat`.
- The deterministic generator (`inputs.py:57-66`) is not a boundary generator. It writes at most 2 records (every unsigned DISPLAY field set to all 0s, then to all 9s), and it never touches signed or packed fields.
- **Fix:** write a real per-field boundary generator driven by the layout (zero, ±1 unit, max, max+1 where it fits, a minus sign on zero, tie values for ROUNDED targets, dates at the top of their PIC range). Add Hypothesis-style random records, and turn generation on in `evaluate()`. Re-run the eval. You should get a real B0 < TwinRun result on M1.

### 2. "Five runs" are really one model sample
- Temperature is 0 and the cache key is identical across seeds, so all 5 runs replay the same Gemini response. The seed only changes which mutants get sampled.
- The README admits this in small print, but the tables read like n=5.
- **Fix:** either use temperature > 0 with the seed in the request (and in the cache key), or report n=1 openly. Judges will ask.

### 3. Coverage and per-function verdicts are computed on the Python, not the COBOL
- `engine.py:361` passes Python coverage.py data to the trust label. If the model drops a branch, Python coverage can still read 100%.
- Every function's `parity` is the module-level result (`engine.py:369`, and `record_attribution` says so). So a single bad record turns every function UNTESTED, and parity passing says nothing about any one function.
- **Fix:** get COBOL statement or paragraph coverage from GnuCOBOL tracing (`cobc -ftraceall`, run with `COB_SET_TRACE=Y`; check the trace format on 3.1.2), and label per paragraph using what the COBOL oracle reached. To localise failures, compare the paragraph traces from both sides for the first record that differs.

### 4. Repair can overfit and sees an incomplete program
- `engine.py:398-402`: the repair prompt includes `json.dumps(self.comparison)`, which contains the **expected oracle output** for each failing record. The repair is then judged on the same records. The model can special-case them and "pass".
- The same prompt sends `self.source` (copybooks not expanded) rather than `expanded_source`, so the model repairs without the record layouts. Translation uses `expanded_source`, so the two steps are inconsistent.
- A repaired program is checked by `validate_translation` only: no `validate_module`, no `validate_file_widths`, no check that function names are preserved, and `functions.json` metadata goes stale.
- **Fix:** split the corpus. Repair sees the train split. The verdict comes from a held-out split plus fresh boundary records. Send `expanded_source`, and run the same validators that translation runs.

### 5. The oracle compiles the analyzer's expansion, not the original program
- `engine.py:290` compiles `expanded_source`, which is TwinRun's own COPY expansion. If the expander has a bug, the "oracle" is wrong too, and both sides agree on the wrong thing.
- **Fix:** compile the original with `cobc -I <copybook dir>`.

### 6. The B0 timeouts on M2 are a configuration problem, not a result
- The gateway's HTTP timeout is hardcoded to 30 s (`gateway.py:152`), and `engine.py:138` doesn't pass the configured timeout through. Whole-program generation by a "thinking" model takes longer than 30 s.
- "B0 failed 5/5 on M2" is a timeout artefact, and replaying the cache repeats it.
- **Fix:** add a separate `request_timeout` setting (about 180 s for translation) and re-run M2 B0.

---

## Should fix

- **The M1 source tells the model the answers.** `program.cbl:83-84` reads "Preserve its December 32 / February 30 behavior in translation", and the date paragraph is named `ADVANCE-LEGACY-DATE`. Remove hints like these from the sample, or keep a "clean" copy for the eval. Otherwise judges can say B0 was coached.
- **TwinRun's output is COBOL-in-Python.** `translation.py:221-226` rejects *every* `BinOp`, so even `i + 1` has to go through `cobol_rt`. The result is a `state['COBOL-NAME']` dict with one `cobol_rt.move` per MOVE, and B0's code is far more readable. Decide on this deliberately, with one of two pitches:
  - "correct by construction, readability second", which the probe above backs up; or
  - allow plain arithmetic on loop counters and indices, and require `cobol_rt` only for assignments to PIC fields.
- **Mutation testing re-runs the oracle for every mutant** (`engine.py:331` → `execute` compiles and runs COBOL each time). Cache the oracle result per corpus. That's about 12 fewer Docker compiles per run.
- **Every accepted repair re-runs mutation in full** (`engine.py:413`). It's fine at a cap of 12 mutants, but slow.
- **"Hazard recall 12/12" grades the team's own work** (planted list vs. analyzer, written by the same people). Keep it in `runs.json`, but don't headline it.
- **`divergences_by_hazard_coarse`** counts every hazard in a failing function. With module-level parity that means every hazard in the program. Drop it until per-paragraph attribution exists.

## Good, keep it

- `runner.py`: Docker with no network, a read-only root filesystem, dropped capabilities, a non-root user, and pid/memory/file-size limits. Detecting deleted inputs and capping output is careful work.
- The analyzer fails closed on unsupported constructs, and M2 was refused for the right reasons (BINARY/COMP, group REDEFINES).
- Mutation counts infrastructure failures as `invalid`, not as kills, so a broken run can't produce a TESTED label.
- Review decisions bound to evidence hashes (stale approvals can't carry over), a gateway that never invents a cost, and failures kept in the results.
- The frontend is wired to the real API, with Playwright tests.

---

## What this means for the plan (updates `AUDIT.md`)

1. **The thesis is now supported by a measurement, not a hypothesis.** Lead the pitch with: "One-shot Gemini passed every test we wrote by hand. Boundary inputs generated from the copybook found 2 silent corruptions in 10 records, one of which changed the record width. TwinRun's translation passed."
2. **Priority order for the remaining days:** #1 (corpus generator and eval turned on), then #4 (held-out repair), #3 (COBOL-side coverage), #6 (re-run M2), #2 (honest n). After those, everything else is polish.
3. **Make sure all three of you can explain this code.** Most of it came from an agent in one session, and finals Q&A will test whether the team understands the sandbox, the runtime and the trust rules.

## Housekeeping from this review

- I didn't modify the branch. I read it from a temporary worktree outside the repo.
- I built the Docker image `twinrun-runtime:local` on this machine from the branch's `Dockerfile`.
- The one-off probe script was replaced by `twinrun verify` and `make demo`.
