import type { Bundle, IndexRun } from "./types";

/**
 * The run as a batch job. Each pipeline stage is a step with a condition code,
 * the way a mainframe operator reads a job log:
 *   0000 clean · 0004 needs inspection · 0008 disagreement · 0012 failed closed
 *   FLUSH: the step did not run (a prior step ended the job, or it was off).
 * Codes are derived only from artifacts the pipeline wrote; nothing is re-judged here.
 */
export type RC = 0 | 4 | 8 | 12 | "FLUSH";
export type StepId = "analyze" | "corpus" | "oracle" | "translate" | "diff" | "holdout" | "repair" | "mutate" | "trust" | "evidence";

export type Step = { id: StepId; number: string; name: string; rc: RC; summary: string };

export const STEP_ORDER: { id: StepId; name: string; what: string }[] = [
  { id: "analyze", name: "ANALYZE", what: "Map paragraphs, file layouts, dependencies and hazards. TwinRun translation rejects unsupported constructs; baseline verification can still compare their outputs." },
  { id: "corpus", name: "CORPUS", what: "Generate boundary records from the record layout (no model), add the seed records, freeze and hash them, and hold a quarter back that repair never sees." },
  { id: "oracle", name: "ORACLE", what: "Compile the original source with GnuCOBOL and run it in a sandbox (no network, read-only, capped). Its output is the reference. A statement trace gives COBOL coverage." },
  { id: "translate", name: "TRANSLATE", what: "The model proposes Python, one paragraph at a time onto cobol_rt (TwinRun) or the whole program at once (B0/B1). Each proposal is validated before it is accepted." },
  { id: "diff", name: "EXECUTE", what: "Run the Python on the same frozen records in the same sandbox and compare every output record, field by field, with the oracle." },
  { id: "holdout", name: "HOLDOUT", what: "Run both sides on the held-out records. A fix that only memorised the training records fails here." },
  { id: "repair", name: "REPAIR", what: "If records differ, send the model the failing training records and the oracle's answer, then judge the repaired program again from scratch." },
  { id: "mutate", name: "MUTATE", what: "Plant small bugs in the accepted Python. If the corpus still passes with a bug in it, that code path is not really tested." },
  { id: "trust", name: "TRUST", what: "Label each paragraph from the evidence: TESTED, PARTIAL, UNTESTED or FAILING. A label is parity on tested inputs, never proof of equivalence." },
  { id: "evidence", name: "EVIDENCE", what: "Every model call, step and hash is in the ledger, so the verdict can be checked and replayed offline." },
];

const ran = (b: Bundle, stage: string) => b.ledger.some((r) => r.stage === stage);
const failedAt = (b: Bundle, stage: string) => b.status === "failed" && b.stage === stage;

// Keep in step with the ValueError raised in twinrun/engine.py translate(); tests/test_engine.py pins it.
export const subsetBlocked = (b: Bundle) =>
  b.status === "failed" && !!b.analysis?.unsupported.length &&
  !!b.error?.startsWith("Unsupported COBOL");

export function steps(b: Bundle): Step[] {
  const res = b.result;
  const unsupported = b.analysis?.unsupported ?? [];
  const train = b.diff.train;
  const hold = b.diff.holdout;
  const flushed = (s: string) => b.status === "failed" && !ran(b, s);
  const out: Step[] = [];
  const add = (id: StepId, rc: RC, summary: string) => {
    const i = STEP_ORDER.findIndex((s) => s.id === id);
    out.push({ id, number: `STEP${String((i + 1) * 10).padStart(3, "0")}`, name: STEP_ORDER[i].name, rc, summary });
  };

  const blocked = subsetBlocked(b);
  add("analyze", blocked || failedAt(b, "analyze") ? 12 : unsupported.length ? 4 : b.analysis ? 0 : "FLUSH",
    unsupported.length ? `${unsupported.length} ${blocked ? "unsupported constructs: failed closed" : "subset warnings · verification allowed"}` :
      b.analysis ? `${b.analysis.paragraphs.length} paragraphs · ${b.analysis.hazards.length} hazards` : "no analysis");

  const trainCount = countRecords(b, "train");
  const holdCount = countRecords(b, "holdout");
  add("corpus", trainCount ? 0 : "FLUSH", trainCount ? `${trainCount} train · ${holdCount} held out` : "not built");

  const oracle = b.outputs.train.oracle;
  const cov = res?.cobol_coverage;
  add("oracle", oracle ? (oracle.status === "ok" ? 0 : 12) : "FLUSH",
    oracle ? `${oracle.status}${cov ? ` · ${cov.covered}/${cov.total} statements` : ""}` : "not run");

  const translated = !!b.translation.program;
  const translateFailed = failedAt(b, "translate") && !unsupported.length;
  add("translate", translateFailed ? 12 : translated ? 0 : "FLUSH",
    translateFailed ? short(b.error) : translated ? `${b.translation.program!.split("\n").length} lines of Python` : unsupported.length ? "flushed: job ended at ANALYZE" : "not run");

  add("diff", train ? (train.parity ? 0 : 8) : "FLUSH",
    train ? `${train.matched}/${train.total} output records identical` : "not run");
  add("holdout", hold ? (hold.parity ? 0 : 8) : "FLUSH",
    hold ? `${hold.matched}/${hold.total} held-out output records` : "no held-out split");

  const repairs = b.ledger.filter((r) => r.stage === "repair" && r.status === "ok" && typeof r.attempt === "number" && !r.prompt_hash).length;
  const repairFail = b.ledger.some((r) => r.stage === "repair" && r.status === "failed");
  const repairing = b.status === "running" && b.stage === "repair";
  add("repair", ran(b, "repair") ? (repairFail ? 8 : repairs || repairing ? 4 : 0) : "FLUSH",
    ran(b, "repair")
      ? repairFail ? "Repair failed" : repairing ? "Repair in progress" :
        repairs ? `${repairs} repair${repairs === 1 ? "" : "s"} applied` : "No repair applied"
      : (train && !train.parity ? "off for this config" : "not needed"));

  const m = b.mutation;
  add("mutate", m && m.total ? (m.killed === m.total ? 0 : 4) : "FLUSH",
    m && m.total ? `${m.killed}/${m.total} mutants killed` : "not run");

  const fns = res?.functions ?? [];
  const worst = fns.some((f) => f.trust === "FAILING") ? 8 : fns.some((f) => f.trust !== "TESTED") ? 4 : 0;
  add("trust", fns.length ? worst : "FLUSH",
    fns.length ? `${fns.filter((f) => f.trust === "TESTED").length}/${fns.length} paragraphs TESTED` : "no labels");

  add("evidence", b.ledger.length ? 0 : "FLUSH", `${b.ledger.length} ledger events`);
  if (b.status === "failed") {
    for (const s of out) if (s.rc === "FLUSH" && flushed(s.id === "diff" ? "diff" : s.id)) s.summary = "flushed: job ended earlier";
  }
  return out;
}

export function jobRC(list: Step[]): RC {
  const codes = list.map((s) => s.rc).filter((c): c is 0 | 4 | 8 | 12 => c !== "FLUSH");
  return codes.length ? (Math.max(...codes) as RC) : "FLUSH";
}

/** RC for an index row (used by comparisons without loading the bundle). */
export function rowRC(r: IndexRun): RC {
  if (r.status !== "ok") return 12;
  if (!r.parity) return 8;
  return (r.functions_needing_inspection ?? 0) > 0 ? 4 : 0;
}

export function rcText(rc: RC): string {
  return rc === "FLUSH" ? "FLUSH" : `RC ${String(rc).padStart(4, "0")}`;
}
export function rcWord(rc: RC): string {
  return rc === 0 ? "clean" : rc === 4 ? "needs review" : rc === 8 ? "disagrees" : rc === 12 ? "failed closed" : "not run";
}

export function countRecords(b: Bundle, split: "train" | "holdout"): number {
  const files = b.corpus[split]?.files ?? {};
  return Object.values(files).reduce((n, f) => n + f.text.split("\n").filter(Boolean).length, 0);
}

function short(text?: string | null) {
  if (!text) return "failed";
  return text.length > 70 ? text.slice(0, 67) + "…" : text;
}
