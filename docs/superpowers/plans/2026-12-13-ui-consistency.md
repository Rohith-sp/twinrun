# UI consistency and evidence-label fixes

User direction: **Blue product style** — keep the landing page identity and
restyle the dashboard to match, with cleaner type and less decoration.

## Scope / design
- Operate dashboard: white/navy/blue shared palette, Inter UI, mono only for
  actual code, hashes and condition codes. Light sidebar, compact blue selection,
  rounded but restrained controls. Preserve all recorded evidence and workflow.
- Desktop: fixed-height shell header in normal layout flow, independently
  scrollable rail/main, readable tables with neutral alternating rows.
- Mobile: compact run selectors and an explicit steps disclosure, not a
  screenful of navigation before evidence.
- Landing: retain blue brand and mascots but reduce scale/clutter, keep content
  visible during load, remove misleading illustrative parity, no new claims.
- Correct baseline subset warnings, actual repair counts, and input/output labels.
- No model calls, no provider keys in screenshots or commits.

## Tasks
- [x] Regression tests RED: truthful baseline/repair labels; responsive shell.
- [x] Implement evidence-label fixes and shared blue styling.
- [x] Render home/dashboard at desktop, mobile and intermediate width.
- [x] Audit, polish material findings, fresh finish review.
- [x] Update design documentation and status; verify build/tests.
- [x] Commit and push only reviewed changes; never .env or SSH keys.
