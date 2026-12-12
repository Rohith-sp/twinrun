---
name: TwinRun dashboard
description: A translation run read as a batch job log, step by step, with condition codes.
colors:
  paper: "#fbfcf9"
  paper-2: "#f1f6ee"
  green-bar: "#e5efdf"
  green-bar-strong: "#cfe1c5"
  ink: "#13261c"
  ink-2: "#3a4f42"
  ink-3: "#5a6e61"
  rule: "#c3d3bf"
  rule-strong: "#93ab8f"
  fanfold: "#1c4430"
  fanfold-deep: "#143424"
  fanfold-ink: "#eef5ec"
  fanfold-ink-2: "#b8cfbd"
  fanfold-line: "#2d5a43"
  ribbon-red: "#b3261e"
  ribbon-red-bg: "#fbe8e5"
  inspect-amber: "#7d5200"
  inspect-amber-bg: "#fbf0d6"
  clean-green: "#1d6a39"
  clean-green-bg: "#e1f1e3"
  guide-blue: "#1c4f9c"
  guide-blue-bg: "#e6eefa"
typography:
  headline:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  section:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "\"tnum\" 1"
  label:
    fontFamily: "Archivo, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 600
  data:
    fontFamily: "JetBrains Mono, ui-monospace, Menlo, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.55
  condition-code:
    fontFamily: "JetBrains Mono, ui-monospace, Menlo, monospace"
    fontSize: "12px"
    fontWeight: 600
rounded:
  sm: "2px"
spacing:
  xs: "6px"
  sm: "10px"
  md: "16px"
  lg: "20px"
  xl: "32px"
components:
  button:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "34px"
  button-primary:
    backgroundColor: "{colors.fanfold}"
    textColor: "{colors.fanfold-ink}"
    rounded: "{rounded.sm}"
    padding: "0 14px"
    height: "34px"
  button-primary-hover:
    backgroundColor: "{colors.fanfold-deep}"
  input:
    backgroundColor: "#ffffff"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "36px"
  rc-clean:
    backgroundColor: "{colors.clean-green-bg}"
    textColor: "{colors.clean-green}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.sm}"
    padding: "1px 6px"
  rc-inspect:
    backgroundColor: "{colors.inspect-amber-bg}"
    textColor: "{colors.inspect-amber}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.sm}"
    padding: "1px 6px"
  rc-disagrees:
    backgroundColor: "{colors.ribbon-red-bg}"
    textColor: "{colors.ribbon-red}"
    typography: "{typography.condition-code}"
    rounded: "{rounded.sm}"
    padding: "1px 6px"
  rc-failed-closed:
    backgroundColor: "{colors.ribbon-red}"
    textColor: "#ffffff"
    typography: "{typography.condition-code}"
    rounded: "{rounded.sm}"
    padding: "1px 6px"
  panel-head:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink}"
    padding: "9px 12px"
  guide:
    backgroundColor: "{colors.guide-blue-bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "14px 16px"
---

# Design System: TwinRun dashboard

Scope: the `/dashboard` surface (`web/app/dashboard/`, `web/components/dashboard/`). The landing and review pages predate it and keep their own styles.

## Overview

**Creative North Star: "The Job Log"**

A translation run reads like a batch job's printed output. Each pipeline stage is a job step (STEP010 to STEP100) carrying a COBOL condition code, and the job's code is the worst of its steps. A mainframe engineer recognises the convention at a glance, and a judge learns it from one legend: 0000 clean, 0004 inspect, 0008 disagrees, 0012 failed closed, FLUSH not run.

The materials are green-bar continuous stationery and fanfold forms: light stock, green bands on long tables, a deep fanfold-green shell, and a two-colour ribbon where black agrees and red disagrees. There is no ornament beyond what a printout carries. Evidence comes first, and every number links to the artifact that produced it.

**Key Characteristics:**
- Condition codes on every step, run and comparison cell.
- Green-bar banding in groups of three rows on every data table.
- Failed runs never disappear: they stay in each comparison, with their reason.
- Monospace only for code, data and measurements. The UI voice is Archivo.

## Colors

Paper and ink, with green-bar bands and a fanfold-green shell. Red is reserved for disagreement.

### Primary
- **Fanfold green** (#1c4430): the header, the primary button, the active tab rule. **Fanfold deep** (#143424) is the job-step rail and the hover state.

### Neutral
- **Paper** (#fbfcf9) is the page stock. **Paper 2** (#f1f6ee) is panel heads and table heads.
- **Green bar** (#e5efdf) bands table rows. **Green bar strong** (#cfe1c5) is row hover and selection.
- **Ink** (#13261c), **Ink 2** (#3a4f42) and **Ink 3** (#5a6e61) are text in three strengths. **Rule** (#c3d3bf) and **Rule strong** (#93ab8f) are lines.

### Status
- **Ribbon red** (#b3261e) marks disagreement (RC 0008) and, filled, a failed-closed job (RC 0012).
- **Inspect amber** (#7d5200) marks RC 0004: parity holds, but evidence is missing.
- **Clean green** (#1d6a39) marks RC 0000.
- **Guide blue** (#1c4f9c) is used only for the guide panel, focus rings and the selected row.

**The Two-Ribbon Rule.** Red means COBOL and Python disagree, or the job refused to run. Never use red for decoration or emphasis.

## Typography

**UI font:** Archivo (self-hosted through next/font), a grotesque with a typewriter-era industrial character.
**Data font:** JetBrains Mono, with ligatures off so that `>=` and `!=` print the way the source wrote them.

### Hierarchy
- **Headline** (700, 26px, 1.2, -0.015em): the step name.
- **Title** (700, 19px): view titles.
- **Section** (600, 15px): panel heads.
- **Body** (400, 15px/1.5, tabular figures): prose, capped at 72–78ch.
- **Label** (600, 12px): table heads, job-card field names.
- **Data** (13px/1.55): code listings, record fields, hashes, counts.
- **Condition code** (600, 12px mono): RC badges.

**The Costume Rule.** Monospace sets code, records, hashes, counts and job-step identifiers (STEP050 EXECUTE), as a job log prints them. It never sets a label, button or sentence.

## Layout

- **Shell:** a 56px sticky header, a 296px job-step rail (sticky, full height) and a main column (24px 32px padding).
- **Main column:** the job card, then the step header with Previous and Next, then a lede, an optional guide panel, figures, tabs, and panels.
- **Breakpoints:** two-column grids collapse at 1100px. At 860px the rail stacks above the content and becomes static.
- **Spacing rhythm:** 6, 10, 16, 20 and 32px.

## Elevation & Depth

Flat. There are no shadows, and depth comes from tone only: paper, paper-2 heads and fanfold shell. The only inset is the 1px guide-blue outline on a selected table row.

## Shapes

Hairline rules and 2px corners everywhere, like a form, not a card. Panels are bordered boxes with a tinted head. Within a panel, nesting uses rules, never a second box.

## Components

- **Job step (rail):** the step number in mono, the name in caps mono, the RC badge on the right and a one-line outcome beneath. The active step is a paper-coloured slab.
- **RC badge:** a 1px currentColor border, 2px radius and mono 12px text, in clean, inspect or disagrees tints. Failed closed is filled red with white text. FLUSH is dashed, in ink-3.
- **Job card:** five equal fields (job, configuration, model, corpus sha256, COBOL coverage), then the job's RC and its verdict sentence.
- **Figures:** a row of measured numbers in data type, each with a 12px label. Every figure is a measurement, never decoration.
- **Tables:** sticky paper-2 heads; green-bar bands on rows 1–3 of every six; numbers right-aligned in mono. Rows open on click or Enter.
- **Guide panel:** a guide-blue border and tint, holding step-specific hints about what to look at next. The header toggle hides it.
- **Buttons:** 34px high with a 2px radius. Secondary buttons are paper with a rule-strong border; primary buttons are fanfold green.
- **Inputs:** 36px high on white, with a rule-strong border. An invalid input gets a red border.
- **Tabs:** underline tabs, with a 2px fanfold rule on the selected tab.

## Do's and Don'ts

### Do:
- **Do** give every step, run and comparison cell its condition code (RC 0000/0004/0008/0012/FLUSH).
- **Do** keep failed and failed-closed runs in every comparison, with their reason, in ribbon red.
- **Do** band long tables in groups of three rows with green bar (#e5efdf).
- **Do** say "not measured" or "not recorded" when evidence is absent, never 0.

### Don't:
- **Don't** use shadows, gradients or radii above 2px.
- **Don't** use red for anything except disagreement or refusal.
- **Don't** set labels, buttons or prose in monospace.
- **Don't** nest a bordered box inside a panel.
