---
name: TwinRun
description: A shared blue product identity for translation verification and its evidence.
colors:
  bg: "#f5f8fd"
  surface: "#ffffff"
  surface-2: "#eef3fb"
  ink: "#0b1b3a"
  muted: "#5b6b86"
  line: "#dbe4f3"
  blue: "#1a6bff"
  blue-deep: "#0a4fd6"
  blue-soft: "rgba(26, 107, 255, .10)"
  green: "#16713d"
  green-soft: "#e3f6ec"
  red: "#b42332"
  red-soft: "#fde8ea"
  amber: "#805611"
  amber-soft: "#fdf3dc"
  bar: "#f8fafd"
  bar-strong: "#eaf1ff"
  ink-2: "#3e506c"
  rule-strong: "#c6d3e6"
  blue-bg: "#edf3ff"
typography:
  display:
    fontFamily: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'
    fontSize: "clamp(40px, 5vw, 68px)"
    fontWeight: 700
    lineHeight: 1.08
    letterSpacing: "-0.035em"
  headline:
    fontFamily: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.015em"
  title:
    fontFamily: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body:
    fontFamily: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif'
    fontSize: "12px"
    fontWeight: 600
  code:
    fontFamily: 'JetBrains Mono, ui-monospace, "SFMono-Regular", Menlo, monospace'
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.55
  condition-code:
    fontFamily: 'JetBrains Mono, ui-monospace, "SFMono-Regular", Menlo, monospace'
    fontSize: "11px"
    fontWeight: 500
rounded:
  radius: "14px"
  radius-sm: "8px"
  compact: "4px"
  run-card: "10px"
  pill: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  xxl: "24px"
  section: "28px"
  wide: "32px"
components:
  button-primary:
    backgroundColor: "{colors.blue-deep}"
    textColor: "{colors.surface}"
    rounded: "{rounded.radius-sm}"
    padding: "8px 14px"
    height: "40px"
  button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.radius-sm}"
    padding: "8px 14px"
    height: "40px"
  button-landing:
    backgroundColor: "{colors.blue-deep}"
    textColor: "{colors.surface}"
    rounded: "{rounded.radius}"
    padding: "14px 28px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.radius-sm}"
    padding: "0 12px"
    height: "42px"
  rc-clean:
    backgroundColor: "{colors.green-soft}"
    textColor: "{colors.green}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.compact}"
    padding: "3px 6px"
  rc-inspect:
    backgroundColor: "{colors.amber-soft}"
    textColor: "{colors.amber}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.compact}"
    padding: "3px 6px"
  rc-disagrees:
    backgroundColor: "{colors.red-soft}"
    textColor: "{colors.red}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.compact}"
    padding: "3px 6px"
  rc-failed-closed:
    backgroundColor: "{colors.red}"
    textColor: "{colors.surface}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.compact}"
    padding: "3px 6px"
  panel:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.radius-sm}"
  guide:
    backgroundColor: "{colors.blue-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.radius-sm}"
    padding: "16px 20px"
---

# Design System: TwinRun

## Overview

**Creative North Star: "Blue product style"**

One light-theme product identity connects the existing blue landing brand and the dashboard: white surfaces, navy text, precise blue actions and Inter interface typography. The approved existing landing look and user-provided screenshot pin the direction; this guide replaces the former green job-log world, not the verification workflow.

The interface is clear, restrained and evidence-led. Step sequence, condition codes, comparisons and inspectable artifacts remain functional product content, not a terminal costume. Small landing mascots provide personality without competing with the product or migrating into the dashboard.

**Key Characteristics:**
- White surfaces, navy text and blue interaction states across the product.
- Inter for interface text; monospace reserved for code, hashes and RC identifiers.
- Evidence remains inspectable, including failed and failed-closed runs.
- Light theme only; no decorative grid, glow or animated reveals.

Source of truth: `web/app/globals.css`, `web/app/dashboard/dashboard.module.css`, `web/components/sitenav.module.css` and `web/app/landing.module.css`. Frontmatter records their current reusable values. Surface-specific mode and workflow live in `.impeccable/surfaces/`, not in global tokens.

## Colors

Blue identifies action and selection; cool whites and navy carry the interface. Color always accompanies a label, condition code or other visible state.

### Primary
- **Product blue** (`blue`) marks brand details, links and focus.
- **Action blue** (`blue-deep`) fills primary buttons and marks active navigation and tabs.
- **Soft blue** (`blue-soft`, `blue-bg`, `bar-strong`) separates badges, guided context, selected rows and hover states.

### Neutral
- **Cool canvas** (`bg`) sits behind **White surface** (`surface`); **Cool inset** (`surface-2`) distinguishes headers and supporting regions.
- **Navy ink** (`ink`), **Secondary ink** (`ink-2`) and **Muted slate** (`muted`) establish text hierarchy.
- **Cool rule** (`line`, `rule-strong`) separates panels, table rows and controls.
- **Evidence stripe** (`bar`) bands alternate table rows, never green stationery.

### Status
- **Verified green** (`green`, `green-soft`) means clean evidence or additions, not brand identity.
- **Inspect amber** (`amber`, `amber-soft`) means partial or missing evidence requiring inspection.
- **Mismatch red** (`red`, `red-soft`) means disagreement, invalid input, destructive action or failure; failed closed uses a filled red badge.

**The Meaning Before Color Rule.** Blue is interaction, green is a measured success state, amber requests inspection and red signals a problem. Never turn a status color into the shell identity.

## Typography

**Interface and display font:** Inter with the system fallbacks recorded above, resolved through the global `--font` stack.
**Code font:** JetBrains Mono through `--mono`, with code ligatures disabled.

- **Display:** landing headline; section headings use the observed `clamp(28px, 3.6vw, 44px)` scale.
- **Headline / title:** dashboard step and view headings; the step heading becomes 24px at the mobile breakpoint.
- **Body:** dashboard prose; explanatory lines generally stay within 72–78ch. Landing ledes use `clamp(17px, 2vw, 20px)` and 1.6 line height.
- **Label:** field names and table heads. Buttons and ordinary navigation also use Inter.
- **Code / condition-code:** source, code-like record payloads, hashes and RC identifiers. Ordinary counts and measurements use Inter with tabular numerals.

**The No Costume Rule.** Monospace is for code, hashes and RC identifiers, not navigation names, buttons, prose or ordinary measurements. A fixed-width record payload is code-like evidence, not a reason to style the whole interface as a terminal.

## Layout

- Shared landing/site containers stop at 1280px with 24px horizontal gutters. The shared site navigation is a white, bordered 64px bar; its sticky behavior is not the dashboard shell model.
- Desktop dashboard is a `100dvh` flex column with overflow contained. The header stays in normal flow, does not shrink, and has an 80px minimum height with `12px 24px` padding. Do not use fixed-header height subtraction.
- The remaining dashboard body is a grid with `flex: 1` and `min-height: 0`; sidebar and main scroll independently. The sidebar is 272px; the main uses `minmax(0, 1fr)` and `28px 32px 64px` padding.
- At 1100px, the sidebar becomes 248px, multi-column evidence/form grids collapse, and the run summary becomes two columns.
- At 860px, a collapsible steps disclosure precedes the selected evidence. The closed state prioritizes evidence; opening steps shows the rail instead of main evidence. Selecting a step closes navigation and focuses main; the header Run action also closes mobile navigation. Keep the disclosure keyboard-operable with an explicit expanded state.
- Mobile dashboard content uses `18px 14px 48px` padding. Code, records and wide tables scroll locally rather than widening the page.
- Landing sections use generous 80px vertical spacing. Their responsive illustration and content arrangement must keep mascots subordinate and small.

## Elevation & Depth

Tone and thin borders do most of the work. Dashboard panels are flat; the selected table row gets an inset blue outline. Global cards and landing evidence previews may use the existing `--shadow`; `--shadow-blue` is a small structural shadow, not a glow. Exact shadow values are in the sidecar and global CSS.

Short color/border transitions support state changes. Landing content is static and always visible, without reveal animations; global decorative grids are removed. Loading feedback is functional, not decorative, and respects reduced motion.

## Shapes

Soft, practical corners replace the old squared printout treatment. Shared cards and landing buttons use `radius`; dashboard panels, fields, navigation items and buttons use `radius-sm`. Run summaries use the observed 10px corner, compact RC badges use 4px, and global status badges use pill corners. Fine 1px borders organize evidence without ornament.

## Components

### Buttons and fields
- Dashboard controls are compact white secondary controls or blue primary controls, with visible borders and focus. Primary hover uses `#083da8` with white text.
- Global landing buttons use the larger padding and radius in `button-landing`. Their observed hover is `#083da8`.
- Dashboard fields are white, 42px high, with stronger cool borders. Invalid inputs receive a red border; disabled buttons use reduced opacity and a disabled cursor.
- Global focus is a 3px navy outline with 3px offset; dashboard focus is a 2px blue outline with 2px offset.

### Navigation and mobile steps
- Desktop steps retain their sequence, outcome and RC. Names and outcome text use Inter; current selection has a soft blue surface, blue text and a visible border.
- Tabs use Inter with a 2px blue active underline. Shared site links use navy text, soft hover and a blue current-page state.
- ModuleMap tabs link to the `module-map-panel` panel through their panel ID; preserve the tab/panel accessibility relationship.
- Mobile steps are disclosed before evidence, not an always-expanded block that pushes evidence below the fold. Preserve current-step context while collapsed.

### Evidence surfaces
- The run summary retains its metadata and plain-language verdict. Figures remain measurements backed by artifacts, not decorative KPI cards.
- Tables have sticky cool-tinted headers, alternating cool-neutral stripes, blue hover/selection, and local overflow (currently capped at 560px).
- Source, diff and record inspectors preserve whitespace and field attribution. Red/green diff tints denote removals/additions, not a shell palette.
- RC badges retain `0000` clean, `0004` inspect, `0008` disagrees, `0012` failed closed and dashed `FLUSH` not run. Pair every color with its code and meaning.
- Guides are soft-blue panels with compact Inter text and an action-blue (`blue-deep`) title; their visibility remains controlled by the guided-tour toggle.
- Failed runs stay in comparisons with their reason; absent evidence reads “not measured” or “not recorded,” never a fabricated zero.

## Do's and Don'ts

### Do:
- **Do** preserve the existing blue landing brand across white/navy/blue product surfaces.
- **Do** retain the step sequence, condition codes and inspectable evidence.
- **Do** keep failed and failed-closed runs visible with their reason.
- **Do** say "not measured" or "not recorded" when evidence is absent, never 0.
- **Do** keep desktop header layout in normal flow and sidebar/main scrolling independent.
- **Do** put mobile steps behind a disclosure before evidence.

### Don't:
- **Don't** restore green shell branding, green-bar stationery or terminal-costume typography.
- **Don't** add decorative grids, glow or animated reveals.
- **Don't** set navigation, buttons, prose or ordinary measurements in monospace.
- **Don't** enlarge landing mascots into dominant artwork or add them to dashboard chrome.
- **Don't** introduce a dark theme or alter product facts as part of this visual direction.
