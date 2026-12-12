"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Stepper from "@/components/flow/Stepper";
import FlowHead from "@/components/flow/FlowHead";
import { runMoods } from "@/lib/moods";
import { saveRun, useRunId, useSource } from "@/lib/flow";
import { api, errorMessage, payloadFor, pollRun, type Run } from "@/lib/api";
import s from "@/components/flow/flow.module.css";

export default function RunPage() {
  const source = useSource();
  const id = useRunId();
  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState("");
  const [starting, setStarting] = useState(false);
  const [replay, setReplay] = useState<boolean | null>(null);
  const [generate, setGenerate] = useState(true);
  const [repair, setRepair] = useState(true);
  const [mutation, setMutation] = useState(true);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    if (!id) return;
    const controller = new AbortController();
    pollRun(id, setRun, controller.signal).catch((error) => { if (!controller.signal.aborted) setError(errorMessage(error)); });
    return () => controller.abort();
  }, [id, retry]);
  async function start() {
    if (!source) return;
    setStarting(true); setError("");
    try {
      const queued = await api<{ id: string }>("/runs", { method: "POST", body: JSON.stringify({ ...payloadFor(source), replay: replay ?? source.sample, generate_inputs: generate, repair, mutation }) });
      setRun(null); saveRun(queued.id);
    } catch (error) { setError(errorMessage(error)); }
    finally { setStarting(false); }
  }
  const active = !!id && (!run || run.status === "queued" || run.status === "running");
  const m = runMoods({ hasSource: !!source, started: !!id, status: run?.status, error: run?.error, matched: run?.result?.matched, total: run?.result?.total });
  return <>
    <Stepper current={2} />
    <main className={s.page}>
      <FlowHead title="Translate, run both, diff" cob={m.cob} pie={m.pie}><p>{source ? `${source.name}: original COBOL and translated Python execute against the same inputs. Only server-reported results appear here.` : "Upload a program or load the sample first."}</p></FlowHead>
      {source === undefined && <p role="status">Loading program…</p>}
      {source === null && <Link className="btn" href="/upload">Go to upload</Link>}
      {source && <section className={s.panel}>
        <h2>Run configuration</h2>
        <div className={s.form}>
          <label className={s.check}><input type="checkbox" checked={replay ?? source.sample} disabled={active} onChange={(e) => setReplay(e.target.checked)} />Replay mode: use recorded sample translation, not a live model</label>
          <p>Replay still executes both runtimes. Live mode requires a configured model gateway; replay is available only for the bundled sample.</p>
          <label className={s.check}><input type="checkbox" checked={generate} disabled={active} onChange={(e) => setGenerate(e.target.checked)} />Generate boundary inputs alongside uploaded seeds</label>
          <label className={s.check}><input type="checkbox" checked={repair} disabled={active} onChange={(e) => setRepair(e.target.checked)} />Attempt bounded repair using failing evidence</label>
          <label className={s.check}><input type="checkbox" checked={mutation} disabled={active} onChange={(e) => setMutation(e.target.checked)} />Run mutation probes to assess test strength</label>
          <div className={s.actions}><button type="button" className="btn" disabled={starting || active} onClick={() => void start()}>{starting ? "Submitting run…" : id ? "Start a new run" : "Start run"}</button></div>
        </div>
      </section>}
      {error && <div><p className={s.err} role="alert">{error}</p>{id && run?.status !== "failed" && <button type="button" className="btn ghost" onClick={() => { setError(""); setRetry(retry + 1); }}>Reconnect to run</button>}</div>}
      {id && <div className={s.runTop}>
        <div aria-live="polite"><p>{run?.status ?? "Connecting"} · {run?.stage || "Waiting for server"}</p><small>Run {id}</small>{run?.result && <p>{run.result.matched} / {run.result.total} records matched · {run.result.replayed ? "recorded translation replay" : "live translation"}</p>}</div>
      </div>}
      {run?.ledger?.length ? <section className={s.panel}><h2>Run ledger</h2><pre className={s.json}>{JSON.stringify(run.ledger, null, 2)}</pre></section> : null}
      <div className={s.actions}>{run?.status === "completed" && run.result && <Link className="btn" href="/review">Open review</Link>}<Link className="btn ghost" href="/upload">Change files</Link></div>
    </main>
  </>;
}
