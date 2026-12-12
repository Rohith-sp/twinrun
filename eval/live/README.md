# TwinRun measured evaluation

All runs, including API failures, are retained in `runs.json` and their ledgers.
Parity is on the frozen corpus only: seed records plus deterministic layout-generated records, with every
fourth generated record held out from repair. All configurations and seeds share the same corpus.
Each seed is sent to Gemini with the configured sampling temperature, so runs are separate model samples.
H1 practitioner/manual timing is not fabricated.
Equivalent mutants may survive; module-level parity does not identify a causal COBOL line by itself.

| Module | Configuration | Runs | Failures | Best | Worst | Median |
|---|---|---:|---:|---:|---:|---:|
| m1_interest | B0 | 3 | 0 | 0.9797297297297297 | 0.9628378378378378 | 0.9797297297297297 |
| m1_interest | B1 | 3 | 0 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun | 3 | 1 | 1.0 | 1.0 | 1.0 |
| m1_interest | twinrun-no-repair | 3 | 1 | 1.0 | 1.0 | 1.0 |

| Module | Config | Held-out parity | COBOL coverage | Mutation | Tokens | Cost USD | Repairs | Manual edits | Functions inspected | Elapsed s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| m1_interest | B0 | 0.963 | 0.826 | n/a | 0 | 0 | 0 | 0 | 18 | 13.921 |
| m1_interest | B1 | 1.000 | 0.826 | n/a | 0 | 0 | 3 | 0 | 18 | 25.089 |
| m1_interest | twinrun | 1.000 | 0.826 | 0.792 | 29266 | 0 | 0 | 0 | 12 | 205.918 |
| m1_interest | twinrun-no-repair | 1.000 | 0.826 | 0.792 | 0 | 0 | 0 | 0 | 12 | 44.974 |

Hazard detection is reported per run in `runs.json` against each sample's planted hazards.
Planted lists name key sites, not every hazard the analyzer may legitimately flag, so
precision is a lower bound and recall is the primary measure. `source_map` translates
unexpanded planted coordinates to expanded analysis lines.
`divergences_by_hazard_coarse` counts mismatched records against every hazard present in the
failing function; it is an upper bound, not causal attribution.
Identical cached model requests record zero tokens and cost; use a cold run for operational
usage. Cost is `n/a` when no price is configured even though tokens were spent.
