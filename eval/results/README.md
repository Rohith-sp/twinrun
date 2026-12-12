# TwinRun measured evaluation

All runs, including API failures, are retained in `runs.json` and their ledgers.
Parity is on the frozen seed corpus only. Five fixed mutation seeds do not imply independent model samples:
identical Gemini requests intentionally reuse the same response cache. B1 practitioner/manual timing is not fabricated.
Equivalent mutants may survive; module-level parity does not identify a causal COBOL line by itself.

| Module | Configuration | Runs | Failures | Best | Worst | Median |
|---|---|---:|---:|---:|---:|---:|
| m1_interest | B0 | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun-no-repair | 5 | 0 | 1.0 | 1.0 | 1.0 |
| m2_carddemo | B0 | 5 | 5 | None | None | None |
| m2_carddemo | twinrun | 5 | 5 | None | None | None |
| m2_carddemo | twinrun-no-repair | 5 | 5 | None | None | None |

| Module | Config | Mutation | Coverage | Tokens | Cost USD | Repairs | Manual edits | Functions inspected | Elapsed s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| m1_interest | B0 | n/a | 0.812 | 0 | 0 | 0 | 0 | 30 | 4.327 |
| m1_interest | twinrun | 0.950 | 0.667 | 0 | 0 | 0 | 0 | 30 | 64.101 |
| m1_interest | twinrun-no-repair | 0.950 | 0.667 | 0 | 0 | 0 | 0 | 30 | 63.794 |
| m2_carddemo | B0 | n/a | n/a | 0 | 0 | 0 | 0 | 0 | 434.080 |
| m2_carddemo | twinrun | n/a | n/a | 0 | 0 | 0 | 0 | 0 | 0.028 |
| m2_carddemo | twinrun-no-repair | n/a | n/a | 0 | 0 | 0 | 0 | 0 | 0.024 |

Hazard detection is reported per run in `runs.json` against each sample's planted hazards.
Planted lists name key sites, not every hazard the analyzer may legitimately flag, so
precision is a lower bound and recall is the primary measure. `source_map` translates
unexpanded planted coordinates to expanded analysis lines.
`divergences_by_hazard_coarse` counts mismatched records against every hazard present in the
failing function; it is an upper bound, not causal attribution.
Cost is `n/a` when no price is configured even though tokens were spent.
