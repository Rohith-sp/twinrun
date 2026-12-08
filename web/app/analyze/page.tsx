"use client";
import { useMemo } from "react";
import Link from "next/link";
import Stepper from "@/components/flow/Stepper";
import { analyze, useSource } from "@/lib/flow";
import s from "@/components/flow/flow.module.css";

export default function AnalyzePage() {
  const src = useSource();
  const result = useMemo(() => (src ? analyze(src.text) : null), [src]);

  if (src === undefined) return <><Stepper current={1} /><main className={s.page} /></>;
  if (!src || !result) {
    return (
      <>
        <Stepper current={1} />
        <main className={s.page}>
          <div className={s.head}><h1>Nothing to analyze yet</h1><p>Upload a program or load the sample first.</p></div>
          <div className={s.actions}><Link className="btn" href="/upload">Go to upload</Link></div>
        </main>
      </>
    );
  }
  if ("error" in result) {
    return (
      <>
        <Stepper current={1} />
        <main className={s.page}>
          <div className={s.head}><h1>{src.name}</h1></div>
          <p className={s.err} role="alert">{result.error}</p>
          <div className={s.actions}><Link className="btn" href="/upload">Upload another file</Link></div>
        </main>
      </>
    );
  }

  const lines = src.text.split(/\r?\n/);
  const hz = new Set<number>([...result.dataHazards.map((h) => h.line), ...result.paragraphs.flatMap((p) => p.hazards.map((h) => h.line))]);
  const total = result.paragraphs.reduce((n, p) => n + p.hazards.length, 0) + result.dataHazards.length;

  return (
    <>
      <Stepper current={1} />
      <main className={s.page}>
        <div className={s.head}>
          <h1>Analysis of {src.name}</h1>
          <p>Static pass only: no model and no run. Hazards are pattern matches that tell the translator and the diff what to watch. They are hints, not verdicts.</p>
        </div>

        <div className={s.stats}>
          <div className={s.stat}><b>{result.lines}</b><span>lines</span></div>
          <div className={s.stat}><b>{result.paragraphs.length}</b><span>paragraphs</span></div>
          <div className={s.stat}><b>{total}</b><span>hazard hits</span></div>
          <div className={s.stat}><b>{result.unsupported.length}</b><span>unsupported constructs</span></div>
        </div>

        {result.unsupported.length > 0 && (
          <p className={s.notice}>Unsupported: {result.unsupported.map((u) => `${u.verb} (line ${u.line})`).join(", ")}. These paragraphs will be flagged for manual handling.</p>
        )}

        <div className={s.two}>
          <section className={s.panel}>
            <h2>Paragraphs</h2>
            <ul className={s.rows}>
              {result.paragraphs.map((p) => {
                const cls = [...new Set(p.hazards.map((h) => h.cls))];
                return (
                  <li key={p.name}>
                    <div><b>{p.name}</b><br /><small>lines {p.start}–{p.end}</small></div>
                    <div className={s.chips}>{cls.length ? cls.map((c) => <span key={c} className={s.chip}>{c}</span>) : <small>no hazards found</small>}</div>
                  </li>
                );
              })}
            </ul>
            {result.dataHazards.length > 0 && (
              <>
                <h2>Data division</h2>
                <ul className={s.rows}>
                  {result.dataHazards.map((h, i) => (
                    <li key={i}><div><span className={s.chip}>{h.cls}</span> <small>line {h.line}: {h.reason}</small></div></li>
                  ))}
                </ul>
              </>
            )}
          </section>

          <div className={s.code}>
            <div className={s.codeHead}><span>Source</span><span>hazard lines highlighted</span></div>
            <pre className={s.codeBody}>
              {lines.map((l, i) => <div key={i} className={s.ln} data-hz={hz.has(i + 1) || undefined}><i>{i + 1}</i><span>{l}</span></div>)}
            </pre>
          </div>
        </div>

        <div className={s.actions}>
          <Link className="btn" href="/run">Continue to translate and run</Link>
          <Link className="btn ghost" href="/upload">Change file</Link>
        </div>
      </main>
    </>
  );
}
