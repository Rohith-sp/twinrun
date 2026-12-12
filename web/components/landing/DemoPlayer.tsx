"use client";

import { useEffect, useState } from "react";
import s from "./demo.module.css";

type Scene = { step: string; cap: string; cobol: string[]; py: string[]; status: string; tone: "info" | "ok" | "bad" };

const SCENES: Scene[] = [
  { step: "Upload", cap: "Drop in a COBOL batch program and its input records.", tone: "info", status: "PAYROLL-CALC.cbl · 5 paragraphs · 1,200 records",
    cobol: ["CALC-TAX.", "    COMPUTE WS-TAX ROUNDED", "        = WS-GROSS * 0.0725."], py: ["", "waiting for translation", ""] },
  { step: "Translate", cap: "The model drafts Python one paragraph at a time.", tone: "info", status: "CALC-TAX · translating…",
    cobol: ["CALC-TAX.", "    COMPUTE WS-TAX ROUNDED", "        = WS-GROSS * 0.0725."], py: ["def calc_tax(s):", "    s.tax = round(s.gross * D('0.0725'), 2)", ""] },
  { step: "Run both", cap: "GnuCOBOL runs the original. Python runs on the same inputs.", tone: "info", status: "1,200 records through each side",
    cobol: ["run by GnuCOBOL 3.2", "1,200 records", "output: tax.dat"], py: ["run by Python 3", "1,200 records", "output: tax.out"] },
  { step: "Diff", cap: "Outputs are compared record by record. 13 differ.", tone: "bad", status: "1,187 / 1,200 match · 13 mismatched",
    cobol: ["#112  WS-TAX  217.50", "#388  WS-TAX   93.35", "#904  WS-TAX   41.95"], py: ["#112  WS-TAX  217.5", "#388  WS-TAX   93.34", "#904  WS-TAX   41.94"] },
  { step: "Review", cap: "You accept, edit or reject. Parity on tested inputs, not a proof.", tone: "ok", status: "CALC-TAX edited · ROUND_HALF_UP · evidence pack ready",
    cobol: ["CALC-TAX.", "    COMPUTE WS-TAX ROUNDED", "        = WS-GROSS * 0.0725."], py: ["def calc_tax(s):", "    s.tax = (s.gross * D('0.0725')).quantize(", "        D('0.01'), ROUND_HALF_UP)"] },
];
const MS = 3600;

export default function DemoPlayer() {
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(true);
  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => setI((n) => (n + 1) % SCENES.length), MS);
    return () => clearTimeout(t);
  }, [i, playing]);
  const sc = SCENES[i];
  return (
    <div className={s.player} role="group" aria-label="Product walkthrough, illustrative data">
      <div className={s.chrome}><i /><i /><i /><span>twinrun · PAYROLL-CALC.cbl</span></div>
      <div className={s.main}>
        <ol className={s.steps}>
          {SCENES.map((x, n) => (
            <li key={x.step} data-on={n === i ? "" : undefined} data-done={n < i ? "" : undefined}>
              <button type="button" onClick={() => { setI(n); setPlaying(false); }}><span>{n + 1}</span>{x.step}</button>
            </li>
          ))}
        </ol>
        <div className={s.stage} key={i}>
          <section className={s.pane}><h4><b>CBL</b> COBOL <small>original</small></h4><pre>{sc.cobol.join("\n")}</pre></section>
          <section className={s.pane}><h4><b>PY</b> Python <small>translated</small></h4><pre>{sc.py.join("\n")}</pre></section>
          <p className={s.status} data-tone={sc.tone}>{sc.status}</p>
        </div>
      </div>
      <div className={s.bar}><b key={`${i}${playing}`} style={{ animationDuration: `${MS}ms` }} data-run={playing ? "" : undefined} /></div>
      <div className={s.foot}>
        <p aria-live="polite">{sc.cap}</p>
        <button type="button" className="btn sm ghost" onClick={() => setPlaying((p) => !p)}>{playing ? "Pause" : "Play"}</button>
      </div>
    </div>
  );
}
