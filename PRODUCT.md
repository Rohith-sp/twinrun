# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Hackathon judges** (CODERED'26 finals, 28–29 Dec 2026): technical evaluators watching a guided 7–10 minute demo, usually on a projector, who need to see the mechanism work, not hear it described.
- **Mainframe and modernization engineers** evaluating whether the harness can be trusted: they drill into any number and want the artifact behind it.

Confirmed by the team (12 Dec 2026): the dashboard serves both, a guided walkthrough on top of a dense inspector.

## Product Purpose

TwinRun is a verification harness for COBOL→Python translations. It runs the original COBOL (GnuCOBOL, the oracle) and a candidate Python translation on the same frozen input corpus in a sandbox, and compares their outputs record by record and field by field. Any translator can be judged: a one-shot model translation (B0), the same with an oracle-driven repair loop (B1), or TwinRun's own paragraph-by-paragraph translation onto `cobol_rt`.

Success: a reviewer can see, for each COBOL paragraph, whether the translation is proven on tested inputs, where it is not, and why.

## Positioning

Frontier models already translate COBOL directly. TwinRun's value is the checking step: a deterministic verdict from executing the original, a generated boundary corpus with a held-out split the repair loop never sees, oracle-side statement coverage, mutation testing, and field-level attribution. The deciding evidence: a one-shot translation passed all 8 hand-written seed records and failed 11 of 296 generated records.

## Operating Context

- Demo flow at finals: walk from the COBOL module to its analysis, generated corpus, oracle run, translation, diff, repair, mutation and trust labels; then compare configurations.
- Engineers use the CLI (`twinrun verify`, `make eval`) and the FastAPI backend; the web dashboard reads the same run artifacts.
- Hosting: the Next.js app deploys to Vercel. The backend needs Docker for the sandbox and runs on a separate host; without it the dashboard replays recorded runs.

## Capabilities and Constraints

- Runs on two modules: M1 (self-written interest batch with 12 planted hazards) and M2 (AWS CardDemo `CBCUS01C`, which fails closed on unsupported constructs).
- Model providers: Gemini, Anthropic, Groq, OpenRouter, OmniRoute, any OpenAI-compatible endpoint. Keys are supplied per run and never stored.
- Verdicts are parity on tested inputs only, never a claim of equivalence. Trust labels: TESTED, PARTIAL, UNTESTED, FAILING.
- Terminology: oracle, corpus (train / held-out), parity, paragraph/function, mutant (killed/survived), hazard, attribution (direct/upstream suspects), B0/B1.

## Brand Commitments

- Name: TwinRun. Voice: plain, exact, never overclaiming ("parity on tested inputs; not proof of equivalence").
- Dashboard visual direction chosen by the team: "mainframe ledger", monospace-forward for records and code, green-bar printout and record-layout references, a nod to COBOL heritage without kitsch.

## Evidence on Hand

- Recorded live evaluation (12 Dec 2026, `gemini-3.5-flash`, 3 samples per config): `eval/live/`, `eval/live-m2/`, exported to `web/public/demo/`.
- Offline verify runs of recorded B0 and TwinRun translations: seeds only vs generated corpus.
- Token counts were not recorded for cached runs; cost is unknown without configured prices. Do not invent either.

## Product Principles

1. Show the artifact, not a claim: every number links to the record, line or event that produced it.
2. Fail closed and say so: unsupported constructs, failed runs and untested paths are first-class results.
3. The oracle decides; models only propose.
4. Same view for recorded and live runs.

## Accessibility & Inclusion

Projector legibility: high contrast, large enough type at 1280×720. WCAG AA contrast, keyboard operable, state never conveyed by color alone.
