import { MOCK } from "@/lib/mock";
import type { Paragraph } from "@/lib/mock";
import type { Decisions } from "./store";

export function runStatus(p: Paragraph): "match" | "mismatch" {
  return p.records.mismatched > 0 ? "mismatch" : "match";
}

export function counts(d: Decisions) {
  const c = { accepted: 0, edited: 0, rejected: 0, undecided: 0 };
  for (const p of MOCK.paragraphs) {
    const k = d[p.id]?.kind;
    if (k) c[k]++; else c.undecided++;
  }
  return c;
}

export function buildPack(d: Decisions, generatedAt: string) {
  return {
    tool: "TwinRun",
    claim: MOCK.claim,
    generatedAt,
    note: "Illustrative demo data. No real run was executed.",
    program: MOCK.program,
    summary: counts(d),
    paragraphs: MOCK.paragraphs.map((p) => {
      const dec = d[p.id];
      return {
        id: p.id,
        name: p.name,
        decision: dec?.kind ?? "undecided",
        decidedAt: dec?.at || null,
        runResult: runStatus(p),
        trust: p.trust,
        trustExplanation: MOCK.trustLabels[p.trust],
        records: p.records,
        mutants: p.mutants,
        mismatches: p.diffs,
        cobol: p.cobol,
        pythonTranslated: p.python,
        ...(dec?.kind === "edited" && dec.python != null
          ? { pythonEdited: dec.python, editNote: "Edited after the run. Evidence is from the original translation; re-run needed." }
          : {}),
      };
    }),
  };
}

export function downloadPack(d: Decisions) {
  const at = new Date().toISOString();
  const blob = new Blob([JSON.stringify(buildPack(d, at), null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `twinrun-evidence-${MOCK.program.name.replace(/\.[^.]+$/, "").toLowerCase()}-${at.slice(0, 10)}.json`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function summaryText(d: Decisions) {
  const c = counts(d);
  const lines = MOCK.paragraphs.map((p) => {
    const k = d[p.id]?.kind ?? "undecided";
    return `- ${p.name}: ${k} (${p.records.matched}/${p.records.total} records matched, ${p.mutants.killed}/${p.mutants.total} mutants killed, trust ${p.trust})`;
  });
  return [
    `TwinRun review: ${MOCK.program.name}`,
    `${c.accepted} accepted, ${c.edited} edited, ${c.rejected} rejected, ${c.undecided} undecided`,
    ...lines,
    MOCK.claim,
  ].join("\n");
}
