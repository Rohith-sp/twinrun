---
version: 1
slug: "web-app-dashboard-page-tsx"
primary_target: "web/app/dashboard/page.tsx"
related_targets: []
---

# Surface: Dashboard (/dashboard)

- Scope: web/app/dashboard (new surface in the existing Next.js app; the landing pages keep their own look).
- Mode: Operate.
- Audience: CODERED'26 judges on a projector (guided walkthrough) and modernization engineers (dense inspector). See PRODUCT.md.
- Job: demonstrate every step of the harness on real recorded runs or a live run with the visitor's own LLM key; compare configurations, corpora, translations, records, mutants.
- Proof: recorded evaluation in web/public/demo (24 eval runs, 3 offline verify runs); live runs through the backend bundle endpoint.
- Constraints: Vercel-deployable without the backend; keys never stored server-side; no invented tokens or costs.
- Open decisions: none.

## Direction contract

THESIS: The dashboard is the run's job log. Every pipeline stage is a batch job step with a condition code, so a viewer reads TwinRun the way an operator reads a mainframe batch run: step, return code, evidence. It refuses the category default of KPI tiles over charts.

OWN-WORLD: Green-bar printout and fanfold forms, held to type, palette, density and one move. Light white stock with pale green-bar bands on every table, near-black green ink, a deep fanfold-green shell header and step rail, two-colour ribbon logic: black ink for agreement, ribbon red for disagreement. Archivo for interface text, JetBrains Mono only for records, code, hashes and figures. Square 2px corners, full hairline borders, no shadows-as-decoration.

STORY: The viewer picks a module and a run (recorded or live), steps down the job: analyze, corpus, oracle, translate, execute and diff, repair, mutate, trust, evidence. At each step they see the artifact and its condition code, then open Compare to set one-shot against TwinRun, seeds against generated records, train against held-out, translation against translation.

FIRST VIEWPORT: Shell header (TwinRun, module select, run select, recorded/live source, LLM settings). Left rail: the job's steps, each row "STEP020 CORPUS  RC 0000". Main area: the run card (job header block: module, config, model, corpus hash, overall RC with plain verdict) above the selected step's evidence. Primary action: step through ("Next step") and the guided tour toggle in the header.

FORM: seed:32e03265107e4c90 · grounded list position 6 of 7 (job steps with condition codes as the shell). Raises: from jet-age ticket wallet, "nothing disappears, it cancels" (failed and failed-closed runs stay in every comparison, marked with their reason); from lexicon, guide words (long record lists name the first and last record in view).

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
