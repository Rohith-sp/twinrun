# TwinRun measured evaluation

All runs, including API failures, are retained in `runs.json` and their ledgers.
Parity is on the frozen corpus only: seed records plus deterministic layout-generated records, with every
fourth generated record held out from repair. All configurations and seeds share the same corpus.
Each seed is sent to Gemini with the configured sampling temperature, so runs are separate model samples.
H1 practitioner/manual timing is not fabricated.
Equivalent mutants may survive; module-level parity does not identify a causal COBOL line by itself.

| Module | Configuration | Runs | Failures | Best | Worst | Median |
|---|---|---:|---:|---:|---:|---:|
| m2_carddemo | B0 | 3 | 1 | 1.0 | 1.0 | 1.0 |
| m2_carddemo | B1 | 3 | 0 | 1.0 | 1.0 | 1.0 |
| m2_carddemo | twinrun | 3 | 3 | None | None | None |
| m2_carddemo | twinrun-no-repair | 3 | 3 | None | None | None |

| Module | Config | Held-out parity | COBOL coverage | Mutation | Tokens | Cost USD | Repairs | Manual edits | Functions inspected | Elapsed s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| m2_carddemo | B0 | 1.000 | 0.530 | n/a | 6318 | 0 | 0 | 0 | 6 | 542.512 |
| m2_carddemo | B1 | 1.000 | 0.530 | n/a | 2759 | 0 | 0 | 0 | 9 | 79.634 |
| m2_carddemo | twinrun | n/a | n/a | n/a | 0 | 0 | 0 | 0 | 0 | 0.090 |
| m2_carddemo | twinrun-no-repair | n/a | n/a | n/a | 0 | 0 | 0 | 0 | 0 | 0.097 |

Hazard detection is reported per run in `runs.json` against each sample's planted hazards.
Planted lists name key sites, not every hazard the analyzer may legitimately flag, so
precision is a lower bound and recall is the primary measure. `source_map` translates
unexpanded planted coordinates to expanded analysis lines.
`divergences_by_hazard_coarse` counts mismatched records against every hazard present in the
failing function; it is an upper bound, not causal attribution.
Identical cached model requests record zero tokens and cost; use a cold run for operational
usage. Cost is `n/a` when no price is configured even though tokens were spent.
