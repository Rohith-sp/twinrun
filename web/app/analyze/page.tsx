"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Stepper from "@/components/flow/Stepper";
import { useSource } from "@/lib/flow";
import { api, errorMessage, payloadFor } from "@/lib/api";
import FlowHead from "@/components/flow/FlowHead";
import s from "@/components/flow/flow.module.css";

const LINE_CAP = 400;

type Analysis = {
  expanded_source: string;
  paragraphs: { name: string; start: number; end: number; reads: string[]; writes: string[] }[];
  hazards: { id: string; kind: string; line: number; reason?: string; paragraph?: string }[];
  unsupported: { construct: string; line: number; reason?: string }[];
  calls: unknown[]; data: unknown[]; files: unknown[]; source_map: unknown[];
};

export default function AnalyzePage() {
  const src = useSource();
  const [result, setResult] = useState<Analysis | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!src) return;
    const controller = new AbortController();
    Promise.resolve().then(() => api<Analysis>("/analyze", { method: "POST", body: JSON.stringify(payloadFor(src)), signal: controller.signal }))
      .then(setResult).catch((error) => { if (!controller.signal.aborted) setError(errorMessage(error)); });
    return () => controller.abort();
  }, [src, attempt]);
  const [showAll, setShowAll] = useState(false);
  const allLines = (result?.expanded_source || src?.text || "").split(/\r?\n/);
  const lines = showAll ? allLines : allLines.slice(0, LINE_CAP);
  const hazardLines = new Set(result?.hazards.map((h) => h.line));
  return <>
    <Stepper current={1} />
    <main className={s.page}>
      <FlowHead title={src ? `Analysis of ${src.name}` : src === undefined ? "Loading program…" : "Nothing to analyze yet"}
        cob={error ? "alarm" : !src ? "sleepy" : !result ? "thinking" : result.unsupported.length ? "alarm" : "happy"}
        pie={error ? "alarm" : !src ? "sleepy" : !result ? "thinking" : result.unsupported.length ? "thinking" : "happy"}>
        <p>{src ? "Server analysis expands copybooks and identifies paragraph boundaries, data layout, calls, hazards, and unsupported constructs. These are review hints, not proof of parity." : "Upload a program or load the public sample first."}</p>
      </FlowHead>
      {!src && src !== undefined && <Link className="btn" href="/upload">Go to upload</Link>}
      {src && !result && !error && <p role="status">Analyzing source on the server…</p>}
      {error && <><p className={s.err} role="alert">{error}</p><div className={s.actions}><button type="button" className="btn" onClick={() => { setError(""); setAttempt(attempt + 1); }}>Retry analysis</button><Link className="btn ghost" href="/upload">Change files</Link></div></>}
      {result && <>
        <div className={s.stats}>
          <div className={s.stat}><b>{lines.length}</b><span>expanded source lines</span></div>
          <div className={s.stat}><b>{result.paragraphs.length}</b><span>paragraphs</span></div>
          <div className={s.stat}><b>{result.hazards.length}</b><span>hazards</span></div>
          <div className={s.stat}><b>{result.unsupported.length}</b><span>unsupported constructs</span></div>
        </div>
        {!!result.unsupported.length && <p className={s.notice}>Unsupported constructs need manual handling: {result.unsupported.map((u) => `${u.construct} at line ${u.line}${u.reason ? ` (${u.reason})` : ""}`).join("; ")}.</p>}
        <div className={s.two}>
          <section className={s.panel}>
            <h2>Paragraphs and hazards</h2>
            {!result.paragraphs.length && <p className={s.empty}>No paragraphs found. Check the source format before running.</p>}
            <ul className={s.rows}>{result.paragraphs.map((p) => <li key={p.name}>
              <div><b>{p.name}</b><br /><small>lines {p.start}–{p.end}</small><br /><small>Reads: {p.reads?.join(", ") || "none"} · Writes: {p.writes?.join(", ") || "none"}</small></div>
              <div className={s.chips}>{result.hazards.filter((h) => h.paragraph === p.name).map((h) => <span className={s.chip} key={h.id} title={h.reason}>{h.kind} · {h.line}</span>)}</div>
            </li>)}</ul>
            <details className={s.details}><summary>All hazards ({result.hazards.length})</summary><pre className={s.json}>{JSON.stringify(result.hazards, null, 2)}</pre></details>
            <details className={s.details}><summary>Call graph</summary><pre className={s.json}>{JSON.stringify(result.calls, null, 2)}</pre></details>
            <details className={s.details}><summary>Data layout and file declarations</summary><pre className={s.json}>{JSON.stringify({ data: result.data, files: result.files }, null, 2)}</pre></details>
            <details className={s.details}><summary>Expanded source map</summary><pre className={s.json}>{JSON.stringify(result.source_map, null, 2)}</pre></details>
          </section>
          <div className={s.code}>
            <div className={s.codeHead}><span>Expanded source</span><span>hazard lines highlighted</span></div>
            <pre className={s.codeBody}>{lines.map((line, i) => <div key={i} className={s.ln} data-hz={hazardLines.has(i + 1) || undefined}><i>{i + 1}</i><span>{line}</span></div>)}</pre>
            {allLines.length > LINE_CAP && !showAll && <button type="button" className="btn ghost" onClick={() => setShowAll(true)}>Show all {allLines.length} lines</button>}
          </div>
        </div>
        <div className={s.actions}><Link className="btn" href="/run">Continue to translate and run</Link><Link className="btn ghost" href="/upload">Change files</Link></div>
      </>}
    </main>
  </>;
}
