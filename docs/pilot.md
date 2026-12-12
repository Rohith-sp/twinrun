# Pilot: larger public AWS CardDemo batch scope

This is a proposed pilot, not a measured deployment or a correctness
certification. Start with public Apache-2.0 AWS CardDemo, one batch program
at a time. M2 currently exercises the real CBCUS01C customer-print program;
its easy control flow does not stand in for financial or transaction batch
work. Retain original sources, copybooks, licence notices, revision hashes
and a reviewed adapter diff for each additional module.

## Entry and integration

1. Inventory batch modules and dependency/call graphs at a pinned upstream
   revision. Review unsupported CICS, SQL, VSAM and external calls; exclude
   them or define separately reviewed adapters before making parity claims.
2. Export VSAM to ordered sequential files and transcode EBCDIC deliberately.
   Document key order, duplicate behavior, record widths, signs, packed
   fields, variable-record framing, file status changes and abend mapping.
   Validate each adapter independently; do not hide conversion in prompts.
3. Freeze a public or synthetic seed corpus plus schema-validated boundary
   cases, hash every input, and keep an independently selected holdout
   corpus for repair-overfitting checks.
4. Run GnuCOBOL and generated Python only in bounded, network-disabled
   containers. CI publishes an evidence pack per module with original and
   adapted sources, toolchain versions, hashes, unsupported constructs,
   output diffs, coverage, mutants, review decisions and the full ledger.

## Fair evaluation and review

Run B0 and TwinRun five times per module with fixed seeds, the same model,
corpus, token budget and sandbox; include no-repair ablation when available.
Keep all errors, retries, failures and survivors. Report best, worst and
median output parity, divergences by hazard, branch coverage, mutation
score, manual fixes, functions needing inspection, repair attempts, tokens,
cost and elapsed time. Do not convert reference-fixture checks into model
evaluation scores. If B0 already passes, state that the module was too easy.

Queue review by deterministic trust label. Require typed human sign-off
for every SENSITIVE money, sign, date and error-path function; unresolved
differences and unsupported constructs remain UNTESTED. Record edits and
rerun the full corpus before acceptance. n=1 reviewer timing is anecdotal.
Passing tested records is not proof of equivalence or production approval.

## Customer data residency and security

The public-code pilot needs no confidential data. Before any customer-code
pilot, replace free-tier Gemini access with an approved Vertex AI deployment
in the customer's Google Cloud project and a verified supported region.
Verify model availability, regional processing, logging, retention,
encryption, IAM and contract terms rather than assuming a region setting
guarantees residency. Recheck pricing; never commit API keys or actual
customer data. Approve which source and records may leave the environment.

## Exit gates, effort and next scope

Expand only after reproducible CI output, reviewed adapters, classified
differences, documented unsupported features, and explicit owner sign-off.
Estimate integration effort from actual per-module ledger and reviewer
measurements, not a guessed migration schedule or two-module extrapolation.
Publish remaining risks and rollback/stop criteria (unexplained mismatches,
missing evidence, sandbox failure or data-policy breach).

Wider copybook/runtime coverage and a review queue are likely follow-on
work. Service-boundary suggestions from call/data access graphs, Cloud Run
deployment and full CardDemo migration remain roadmap only.
