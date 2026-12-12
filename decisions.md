# Architectural decisions

## Controlled sample first, then real CardDemo

`samples/m1_interest` is self-written and MIT-licensed so it is safe to send to
Gemini and contains deliberate hazards (ROUNDED, OVERFLOW, signed data, record
layouts, legacy date arithmetic). `samples/m2_carddemo` is the real AWS CardDemo
`CBCUS01C`, pinned to commit `59cc6c2fd7ebd7ef7925cad552a01a4b8b6e4d5e`, with a
manifest recording provenance. M1 is a controlled instrument, not a claim that
the subset covers production COBOL.

## Fail closed on unsupported COBOL

The analyzer rejects constructs outside the documented subset rather than
guessing. Unsupported declarations that precede paragraphs are not forgotten:
they conservatively block a `TESTED` label for the affected module. The runtime
subset and its limits are documented in `docs/cobol_rt_limits.md`.

## Generated Python is untrusted

Model output is executed only inside Docker with no network, a read-only root,
dropped capabilities and memory/PID/CPU limits. Host execution is never allowed.
A timeout alone is not treated as a sandbox.

## Model proposes, deterministic execution decides

Gemini returns structured suggestions only. Synthesis, source-range checks,
call-graph ordering, execution, diffing, mutation and trust labels are performed
by deterministic code. The model never supplies a verdict.

## Translation assembly and validation

Paragraph functions are named from COBOL paragraphs, except that `MAIN` and
`INITIAL-STATE` are suffixed `_para` so they cannot shadow the module entrypoint.
After assembly the engine statically rejects undefined callees, unknown
`cobol_rt` members, invalid runtime imports and `SequentialFile` widths that
contradict copybook record lengths. Validation feedback is fed into bounded
retries; repeated failure aborts the run rather than executing broken code.

`cobol_rt.compare` and a `Decimal` alias are exposed because models repeatedly
and reasonably reach for them; both are thin aliases over deterministic runtime
semantics, not new behaviour.

## Frozen, hash-verified corpus

Inputs are snapshotted atomically with a per-file manifest and a corpus hash.
Reruns verify the manifest before loading, so an edited, missing or extra file
cannot silently change review evidence. Manifest filenames are reserved and may
not collide with user input names.

## Decisions cannot resurrect stale evidence

Review decisions bind the evidence they were made against (result, source,
translation, corpus and provenance hashes). Historical passing evidence never
overrides a newer failing result for a different translation or corpus. Legacy
unbound decision rows are audit-only.

## Mutation verdicts require valid execution

A killed mutant must fail for behavioural reasons after a successful oracle run.
Infrastructure failures, oracle crashes and output-limit results are recorded as
`invalid`, not as kills, so they can never manufacture a `TESTED` label.

## Gemini transport

The gateway is the only Gemini boundary: schema validation, bounded retries with
jitter, `Retry-After` capping, response caching/replay, token/cost accounting and
secret redaction. Pricing uses `input_per_million`/`output_per_million`; unknown
prices record tokens with `cost_usd: null` rather than inventing a cost. Replay
is keyless and cannot enable the network.

`gemini-3.5-flash` was chosen for the verified M1 run because
`gemini-3.5-flash-lite` produced repeated translation defects. The model is
configuration, not a hardcoded claim; evaluation records the exact model used.

## Local ledger while Clearly is unavailable

The Clearly workspace daemon was disconnected during the build, so `status.md`
is the durable local ledger. No tickets or decisions were fabricated in Clearly.

## Measured outcome is reported, not tuned

The five-seed evaluation found M1 too easy: B0, TwinRun and no-repair all reached
full parity, so repair's contribution is unproven on this sample. M2 did not
yield a comparison: TwinRun failed closed on real unsupported constructs and
B0 timed out at the 30 s budget five times. Results and failures stay in
`eval/results/`; the project does not relabel failures or drop the baseline.


## Corpus, coverage and repair are judged on the oracle (review fixes, 12 Dec)

The review found the five-seed evaluation measured eight hand-written records,
replayed one cached model answer five times, computed coverage on the Python
translation, and let repair see the expected output of the records it was then
judged on. Changes:

- **Generated corpus.** Every run extends the seeds with deterministic records
  from the copybook layout (per-field boundaries, literals harvested from the
  PROCEDURE DIVISION, seeded random combinations). No model is needed, and the
  generator does not depend on the hazard list, so it can find divergences
  nobody predicted. On M1 the recorded B0 translation, 8/8 on the seeds, fails
  11/296 generated records (negative zero printed as `-000.00`; `PIC 9(8)`
  overflow widening the record).
- **Held-out split.** Every fourth generated record is held out. Repair sees
  only failing training records; held-out records only enter the verdict.
- **Oracle-side coverage.** Coverage is GnuCOBOL statement trace coverage of
  the original program. File-error paths that no input can reach show as
  uncovered, which keeps those paragraphs at PARTIAL.
- **Original source as oracle.** `cobc -I copybooks` on the uploaded source,
  not TwinRun's COPY expansion.
- **Attribution.** Differing fields map to the paragraphs that write them
  (FAILING) and their data-flow inputs (upstream suspects, UNTESTED).
- **Independent samples.** Evaluation sends each seed with a sampling
  temperature (`eval_sampling`), so seeds are separate model samples.
- **Sample hygiene.** The M1 comment telling the model to preserve the
  "December 32 / February 30" behaviour was removed; line numbers are unchanged.
- **Request timeout.** Gemini requests use `request_timeout` (180 s), because
  the 30 s default cut off whole-program B0 generation on M2.
