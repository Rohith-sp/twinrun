---
version: 1
slug: "web-app-dashboard-page-tsx"
primary_target: "web/app/dashboard/page.tsx"
related_targets: []
---

# Surface: Dashboard (/dashboard)

- Scope: web/app/dashboard and its evidence inspectors, using the shared blue identity in DESIGN.md. The dashboard is Operate; the home page is Persuade and retains its existing blue landing brand.
- Mode: Operate.
- Audience: CODERED'26 judges on a projector (guided walkthrough) and modernization engineers (dense inspector). See PRODUCT.md.
- Job: demonstrate every step of the harness on real recorded runs or a live run with the visitor's own LLM key; compare configurations, corpora, translations, records, mutants.
- Proof: recorded evaluation in web/public/demo (24 eval runs, 3 offline verify runs); live runs through the backend bundle endpoint.
- Constraints: Vercel-deployable without the backend; keys never stored server-side; no invented tokens or costs.
- Open decisions: none.

## Direction contract

THESIS: The dashboard makes a translation run and its evidence easy to operate. Preserve the pipeline step sequence, condition codes, comparisons and inspectors; replace the green job-log costume with the approved white/navy/blue product UI.

OWN-WORLD: "Blue product style," pinned by the user to the existing landing look and supplied screenshot, not a new comp. Shared light-theme tokens from globals.css: white surfaces, navy ink, blue actions and cool-neutral rules. Inter for interface text and ordinary measurements; JetBrains Mono only for code-like evidence, hashes and RC identifiers. Soft practical corners, flat evidence panels, restrained existing card shadows. No decorative grid, glow or animated reveals. Small mascots stay on the landing page, not in dashboard chrome.

STORY: The viewer picks a module and a run (recorded or live), steps down the job: analyze, corpus, oracle, translate, execute and diff, repair, mutate, trust, evidence. At each step they see the artifact and its condition code, then open Compare to set one-shot against TwinRun, seeds against generated records, train against held-out, translation against translation.

FIRST VIEWPORT: White shell header (TwinRun, module select, run select, recorded/live source, LLM settings). Desktop header stays in normal flex flow above the remaining-height body; sidebar and main scroll independently. Left rail: the existing steps and their RC badges, with Inter labels and blue selection. Main: the run summary (module, config, model, corpus hash, overall RC and plain verdict) above selected-step evidence. Primary action: "Next step"; keep the guided-tour toggle.

MOBILE: At 860px and below, a collapsible steps disclosure precedes evidence and preserves current-step context while closed. Opening it shows the rail instead of main evidence; selecting a step closes navigation and focuses main. The header Run action also closes mobile navigation. Use an accessible expanded state. Do not leave the full rail stacked above the evidence or clip controls behind a fixed-height header.

FORM: Existing pipeline navigation and evidence surfaces are retained, without the discarded printout metaphor or seeded-world provenance. Failed and failed-closed runs stay in every comparison with their reason; long record lists retain useful record-range context.

IMPLEMENTATION CHECK: Final corrections use shared red `#b42332`, action-blue guide titles and dark-blue primary hover `#083da8`. Mobile selection closes navigation and focuses main; header Run also closes navigation. ModuleMap tabs link to `module-map-panel` through their panel ID. Global decorative grids are removed and landing content is static and always visible. Remaining mono rules for ordinary numbers, guide words, graph labels, trust labels and mobile step context should be reconciled with the narrower code/hash/RC contract. The sidecar contains actual component values and role metadata, not invented normative color ramps.

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
