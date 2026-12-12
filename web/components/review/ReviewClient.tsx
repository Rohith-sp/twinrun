"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRunId, useSource } from "@/lib/flow";
import { api, downloadEvidence, errorMessage, latestDecisions, pollRun, validateDecision, type Decision, type Run, type RunFunction } from "@/lib/api";
import s from "@/app/review/review.module.css";
import f from "@/components/flow/flow.module.css";
import FlowHead from "@/components/flow/FlowHead";
import Mascot from "@/components/Mascot";
import { reviewMoods } from "@/lib/moods";
import Code from "./Code";
import TopBar from "./TopBar";

function trustClass(trust: RunFunction["trust"]) {
  return trust === "TESTED" ? s.cGreen : trust === "PARTIAL" ? s.cAmber : trust === "FAILING" ? s.cRed : s.cNeutral;
}

function JsonEvidence({ title, value }: { title: string; value: unknown }) {
  return <details className={f.details}><summary>{title}</summary><pre className={f.json}>{JSON.stringify(value ?? "Not reported", null, 2)}</pre></details>;
}

function RecordDiffs({ diffs }: { diffs: unknown[] }) {
  const rows = diffs.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const diff = item as Record<string, unknown>;
    const fields = Array.isArray(diff.fields) && diff.fields.length ? diff.fields : [diff];
    return fields.map((field) => ({ ...diff, ...(field && typeof field === "object" ? field : {}) }));
  });
  const text = (value: unknown) => value == null ? "—" : typeof value === "string" ? value : JSON.stringify(value);
  return <details className={f.details}>
    <summary>Record diffs ({diffs.length})</summary>
    {rows.length ? <div className={s.diffScroll}><table className={s.realDiff}>
      <thead><tr><th>Output</th><th>Record</th><th>Field</th><th>Expected</th><th>Actual</th></tr></thead>
      <tbody>{rows.map((row, i) => <tr key={i}><td>{text(row.output)}</td><td>{text(row.record)}</td><td>{text(row.field)}</td><td><code>{text(row.expected)}</code></td><td><code>{text(row.actual)}</code></td></tr>)}</tbody>
    </table></div> : <p className={f.empty}>No record differences were reported.</p>}
  </details>;
}

function FunctionReview({ fn, busy, onDecision }: { fn: RunFunction; busy: boolean; onDecision: (decision: Decision) => Promise<void> }) {
  const [editing, setEditing] = useState(false);
  const [python, setPython] = useState(fn.python);
  const [reviewer, setReviewer] = useState("");
  const [reason, setReason] = useState("");
  const [signoff, setSignoff] = useState(false);
  const [error, setError] = useState("");
  async function decide(kind: Decision["kind"]) {
    const decision: Decision = { function_id: fn.id, kind, reviewer, reason, signoff, ...(kind === "edited" ? { python } : {}) };
    const invalid = validateDecision(fn.sensitive, decision);
    if (invalid) { setError(invalid); return; }
    setError("");
    await onDecision(decision);
  }
  return <div>
    <div className={s.head}>
      <h1 className={s.title}>{fn.name}</h1>
      <div className={s.headChips}>
        <span className={`${s.chip} ${trustClass(fn.trust)}`}>{fn.trust}</span>
        {fn.cobol_coverage && <span className={`${s.chip} ${fn.cobol_coverage.ratio === 1 ? s.cGreen : s.cAmber}`}>{fn.cobol_coverage.covered}/{fn.cobol_coverage.total} COBOL statements executed</span>}
        {fn.attribution && <span className={`${s.chip} ${fn.attribution === "direct" ? s.cRed : s.cAmber}`}>{fn.attribution === "direct" ? "Writes a differing field" : fn.attribution === "upstream" ? "Upstream suspect" : "Difference not attributable"}</span>}
        <span className={`${s.chip} ${fn.records.mismatched ? s.cRed : fn.records.total ? s.cGreen : s.cNeutral}`}>{fn.records.total ? `${fn.records.matched}/${fn.records.total} records matched` : "No records tested"}</span>
        {fn.sensitive && <span className={`${s.chip} ${s.cAmber}`}>Sensitive · signoff required</span>}
      </div>
    </div>
    <div className={s.panes}>
      <section className={s.pane}>
        <div className={s.paneHead}><h2>Original COBOL <small>lines {fn.source_lines[0]}–{fn.source_lines[1]}</small></h2></div>
        <Code src={fn.cobol} lang="cobol" marks={new Map()} label={`${fn.name} original COBOL`} />
      </section>
      <section className={s.pane}>
        <div className={s.paneHead}><h2>Translated Python</h2><button type="button" className="btn ghost sm" disabled={busy} onClick={() => setEditing(!editing)}>{editing ? "Close editor" : "Edit Python"}</button></div>
        {editing ? <div className={s.editor}><textarea aria-label={`Edit Python for ${fn.name}`} spellCheck={false} value={python} disabled={busy} onChange={(e) => setPython(e.target.value)} /></div> : <Code src={fn.python} lang="python" marks={new Map()} label={`${fn.name} translated Python`} />}
      </section>
    </div>
    <section className={`${f.panel} ${s.realSection}`} aria-label="Function evidence">
      <h2>Evidence, not a verdict</h2>
      <div className={f.form}>
        <p>{fn.explanation || "No explanation was reported by the server."}</p>
        <p>{fn.records.mismatched} mismatched records · Mutation probes: {fn.mutants.killed}/{fn.mutants.total} killed</p>
        {fn.record_attribution && <p>{fn.record_attribution}</p>}
        <p>Model: <code>{fn.model_id || "Not reported"}</code><br />Prompt hash: <code className={s.digest}>{fn.prompt_hash || "Not reported"}</code></p>
      </div>
      <RecordDiffs diffs={fn.diffs} />
      {fn.cobol_coverage && fn.cobol_coverage.uncovered.length > 0 && <details className={f.details}>
        <summary>COBOL statements never executed by the corpus ({fn.cobol_coverage.uncovered.length})</summary>
        <ul>{fn.cobol_coverage.uncovered.map((item) => <li key={item.source_line}><code>{item.source_line}</code> {item.source}</li>)}</ul>
      </details>}
      <JsonEvidence title="Python branch coverage (informational; trust uses COBOL coverage)" value={fn.branch_coverage} />
      <JsonEvidence title="Surviving mutants" value={fn.mutants.survivors} />
      <JsonEvidence title="Translation assumptions" value={fn.assumptions} />
    </section>
    <section className={`${f.panel} ${s.realSection}`}>
      <h2>Record a review decision</h2>
      <div className={f.form}>
        <p>Acceptance is a human decision, not a proof of correctness. Edits are executed and checked again on the server.</p>
        <label>Reviewer <input autoComplete="name" value={reviewer} disabled={busy} onChange={(e) => setReviewer(e.target.value)} placeholder="Your name" /></label>
        <label>Reason <textarea rows={3} value={reason} disabled={busy} onChange={(e) => setReason(e.target.value)} placeholder="What did you verify, change, or reject?" /></label>
        {fn.sensitive && <label className={f.check}><input type="checkbox" checked={signoff} disabled={busy} onChange={(e) => setSignoff(e.target.checked)} />I explicitly sign off on this sensitive function after reviewing its arithmetic, data handling, and evidence.</label>}
        {error && <p className={f.err} role="alert">{error}</p>}
        <div className={f.actions}>
          <button type="button" className="btn" disabled={busy || (editing && python !== fn.python)} onClick={() => void decide("accepted")}>Accept</button>
          {editing && <button type="button" className="btn" disabled={busy || python === fn.python} onClick={() => void decide("edited")}>Save Python and rerun</button>}
          <button type="button" className="btn ghost" disabled={busy} onClick={() => void decide("rejected")}>Reject</button>
        </div>
      </div>
    </section>
  </div>;
}

export default function ReviewClient() {
  const id = useRunId();
  const source = useSource();
  const [run, setRun] = useState<Run | null>(null);
  const [selected, setSelected] = useState(0);
  const [error, setError] = useState("");
  const [live, setLive] = useState("");
  const [busy, setBusy] = useState(false);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    pollRun(id, setRun, controller.signal).catch((error) => { if (!controller.signal.aborted) setError(errorMessage(error)); });
    return () => controller.abort();
  }, [id, revision]);
  async function record(decision: Decision) {
    if (!id) return;
    setBusy(true); setError(""); setLive(decision.kind === "edited" ? "Saving edit and rerunning on the server…" : "Recording decision…");
    try {
      await api(`/runs/${encodeURIComponent(id)}/decisions`, { method: "POST", body: JSON.stringify(decision) });
      await pollRun(id, setRun, new AbortController().signal);
      setLive(decision.kind === "edited" ? "Edit recorded. Server rerun finished; inspect the refreshed evidence." : `${decision.kind === "accepted" ? "Acceptance" : "Rejection"} recorded in the server ledger.`);
    } catch (error) { setError(errorMessage(error)); setLive(""); }
    finally { setBusy(false); }
  }
  async function exportPack() {
    if (!id) return;
    try { await downloadEvidence(id); setLive("Server evidence pack downloaded."); }
    catch (error) { setError(errorMessage(error)); }
  }
  if (!id) return <><TopBar complete={false} onExport={() => setError("Complete a run before exporting evidence.")} /><main className={f.page}>
    <FlowHead title={id === undefined ? "Loading review…" : "No run to review yet"} cob="sleepy"><p>Run your program first. Review only shows actual server results.</p></FlowHead>
    {error && <p className={f.err} role="alert">{error}</p>}
    <div className={f.actions}><Link href="/upload" className="btn">Upload a program</Link><Link href="/run" className="btn ghost">Go to run</Link></div>
  </main></>;
  const functions = run?.result?.functions ?? [];
  const fn = functions[selected] ?? functions[0];
  const ready = run?.status === "completed";
  const decisions = latestDecisions(run?.decisions ?? []);
  const decided = functions.filter((item) => decisions[item.id]).length;
  const complete = functions.length > 0 && decided === functions.length;
  const m = reviewMoods({ failed: run?.status === "failed" || !!error, ready, complete, mismatches: fn?.records.mismatched ?? 0 });
  return <div className={s.page}>
    <TopBar complete={complete} onExport={() => void exportPack()} />
    <div className={s.shell}>
      <aside className={s.rail} aria-label="Functions">
        <div className={s.railHead}><div><p className={s.railTitle}>{source?.name || `Run ${id}`}</p><p className={s.railSub}>{decided}/{functions.length} reviewed · {run?.result?.replayed ? "replay" : "server run"}</p></div></div>
        <ol className={s.plist}>{functions.map((item, i) => <li key={item.id}><button type="button" className={s.pitem} disabled={busy} aria-current={fn?.id === item.id ? "true" : undefined} onClick={() => setSelected(i)}>
          <span className={s.pmain}><span className={s.pname}>{item.name}</span><span className={s.pchips}><span className={`${s.chip} ${item.records.mismatched ? s.cRed : s.cNeutral}`}>{item.records.mismatched} mismatches</span><span className={`${s.chip} ${trustClass(item.trust)}`}>{item.trust}</span>{decisions[item.id] && <span className={`${s.chip} ${decisions[item.id] === "rejected" ? s.cRed : s.cBlue}`}>{decisions[item.id]}</span>}</span></span>
        </button></li>)}</ol>
        <div className={s.railFoot}><p className={s.railMeta}>Run {id}</p><Link href="/run" className="btn ghost sm">Run configuration</Link></div>
      </aside>
      <main className={s.main}>
        <div className={s.statusRow}>
          <span className={s.statusPair}><Mascot character="cob" mood={m.cob} size={64} decorative />{m.pie && <Mascot character="pie" mood={m.pie} size={64} decorative />}</span>
        <p className={s.reviewStatus} role="status">{live || (ready ? "Review server evidence and record your decisions." : `${run?.status || "Connecting"} · ${run?.stage || "Fetching run"}`)}</p>
        </div>
        {complete && <p className={f.notice}>All {functions.length} functions have a recorded decision. Review complete does not mean every function was accepted or every behavior was tested.</p>}
        {error && <div className={s.realSection}><p className={f.err} role="alert">{error}</p><button type="button" className="btn ghost sm" onClick={() => { setError(""); setRevision(revision + 1); }}>Refresh server state</button></div>}
        {fn && <FunctionReview key={`${fn.id}:${fn.python}`} fn={fn} busy={busy || !ready} onDecision={record} />}
        {ready && !fn && <p className={f.empty}>This run returned no function evidence. Check the run ledger or start a new run.</p>}
        <section id="evidence" className={`${f.panel} ${s.realSection}`}>
          <h2>Run evidence and decision ledger</h2>
          <div className={f.form}><p>Record parity: {run?.result ? `${run.result.matched}/${run.result.total} matched` : "Not available"}{run?.result?.splits && Object.entries(run.result.splits).map(([split, item]) => ` · ${split} ${item.matched}/${item.total}`).join("")}{run?.result?.cobol_coverage && ` · COBOL coverage ${run.result.cobol_coverage.covered}/${run.result.cobol_coverage.total} statements`}. Held-out records are never shown to the repair step. Trust labels describe measured evidence, never certainty.</p><div className={f.actions}><button type="button" className="btn" disabled={!ready || busy} onClick={() => void exportPack()}>Download evidence ZIP</button></div></div>
          <JsonEvidence title={`Server ledger (${run?.ledger?.length ?? 0} entries)`} value={run?.ledger} />
          <JsonEvidence title={`Review decisions (${run?.decisions?.length ?? 0} entries)`} value={run?.decisions ?? []} />
        </section>
      </main>
    </div>
  </div>;
}
