"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import Stepper from "@/components/flow/Stepper";
import Mascot from "@/components/Mascot";
import { MOCK } from "@/lib/mock";
import { useSource } from "@/lib/flow";
import s from "@/components/flow/flow.module.css";

const PHASES = ["Translate", "Run both", "Diff"] as const;
const TICK = 700;

export default function RunPage() {
  const src = useSource();
  const [tick, setTick] = useState(0);
  const paras = MOCK.paragraphs;
  const total = paras.length * PHASES.length;
  useEffect(() => {
    if (!src || tick >= total) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const id = setTimeout(() => setTick((t) => t + 1), reduce ? 80 : TICK);
    return () => clearTimeout(id);
  }, [src, tick, total]);

  if (src === undefined) return <><Stepper current={2} /><main className={s.page} /></>;
  if (!src) {
    return (
      <>
        <Stepper current={2} />
        <main className={s.page}>
          <div className={s.head}><h1>Nothing to run yet</h1><p>Upload a program or load the sample first.</p></div>
          <div className={s.actions}><Link className="btn" href="/upload">Go to upload</Link></div>
        </main>
      </>
    );
  }

  const done = tick >= total;
  // cell index = paragraph * 3 + phase, processed in phase-major order per paragraph
  const state = (pi: number, ph: number) => {
    const idx = pi * PHASES.length + ph;
    if (idx < tick) return ph === 2 && paras[pi].status === "mismatch" ? "bad" : "done";
    return idx === tick ? "run" : "todo";
  };
  const mism = paras.filter((p) => p.status === "mismatch").length;

  return (
    <>
      <Stepper current={2} />
      <main className={s.page}>
        <div className={s.head}>
          <h1>Translate, run both, diff</h1>
          <p>Each paragraph is translated, then the original and the Python run on the same inputs, then outputs are compared record by record.</p>
        </div>
        <p className={s.notice}>Backend not connected. This screen replays sample results from mock data{src.sample ? "" : `, not from ${src.name}`}. No model call or GnuCOBOL run happens in this build.</p>

        <div className={s.runTop}>
          <Mascot character="pie" mood={done ? (mism ? "alarm" : "proud") : "thinking"} size={72} />
          <div>
            <p>{done ? `Done. ${mism} of ${paras.length} paragraphs differ and need review.` : `Working on ${paras[Math.min(Math.floor(tick / 3), paras.length - 1)].name}…`}</p>
            <div className={s.progress} role="progressbar" aria-valuemin={0} aria-valuemax={total} aria-valuenow={tick}><i style={{ width: `${(tick / total) * 100}%` }} /></div>
          </div>
        </div>

        <section className={s.panel}>
          <h2>Paragraphs</h2>
          <ul className={s.pipe}>
            {paras.map((p, pi) => (
              <li key={p.name}>
                <b>{p.name}</b>
                <div className={s.cells}>
                  {PHASES.map((ph, k) => {
                    const st = state(pi, k);
                    const label = st === "run" ? "running" : st === "done" ? "done" : st === "bad" ? "differs" : "waiting";
                    return <span key={ph} className={s.cell} data-s={st}>{ph}: {label}</span>;
                  })}
                </div>
              </li>
            ))}
          </ul>
        </section>

        <div className={s.actions}>
          <Link className="btn" href="/review" aria-disabled={!done} style={done ? undefined : { opacity: 0.5, pointerEvents: "none" }}>Open review</Link>
          {!done && <button type="button" className="btn ghost" onClick={() => setTick(total)}>Skip to results</button>}
        </div>
      </main>
    </>
  );
}
