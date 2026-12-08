import type { ReactNode } from "react";
import Mascot from "@/components/Mascot";
import type { MascotMood } from "@/components/Mascot";
import type { Paragraph, Trust } from "@/lib/mock";
import { MOCK } from "@/lib/mock";
import s from "@/app/review/review.module.css";
import type { Decision } from "./store";

export const TRUST_CLASS: Record<Trust, string> = { high: s.cGreen, medium: s.cAmber, low: s.cRed };

function lcsKeep(a: string, b: string): { a: boolean[]; b: boolean[] } {
  const n = a.length, m = b.length;
  const d: number[][] = Array.from({ length: n + 1 }, () => new Array<number>(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--)
      d[i][j] = a[i] === b[j] ? d[i + 1][j + 1] + 1 : Math.max(d[i + 1][j], d[i][j + 1]);
  const ka: boolean[] = [], kb: boolean[] = [];
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (a[i] === b[j]) { ka[i] = kb[j] = true; i++; j++; }
    else if (d[i + 1][j] >= d[i][j + 1]) i++;
    else j++;
  }
  return { a: ka, b: kb };
}

function Marked({ text, keep }: { text: string; keep: boolean[] }) {
  const out: ReactNode[] = [];
  let run = "", inDiff = false;
  const flush = () => {
    if (!run) return;
    out.push(inDiff ? <mark key={out.length}>{run}</mark> : <span key={out.length}>{run}</span>);
    run = "";
  };
  for (let i = 0; i < text.length; i++) {
    const diff = !keep[i];
    if (diff !== inDiff) { flush(); inDiff = diff; }
    run += text[i];
  }
  flush();
  return <>{out}</>;
}

function verdict(p: Paragraph, dec: Decision | undefined): { mood: MascotMood; title: string; body: string } {
  if (dec?.kind === "edited")
    return { mood: "thinking", title: "Edited, needs a re-run", body: "Python was changed after the run. The numbers on this page are from the original translation." };
  if (dec?.kind === "rejected")
    return { mood: "sleepy", title: "Rejected", body: "This paragraph stays in COBOL until a new translation passes a run." };
  if (p.records.mismatched > 0)
    return { mood: "alarm", title: `${p.records.mismatched} records differ`, body: "COBOL and Python disagree on tested inputs. Check the mismatch table before deciding." };
  if (p.trust === "medium")
    return { mood: "thinking", title: "Matched, but weak tests", body: "Every tested record matched, yet some mutants survived. Inputs may not exercise every branch." };
  return { mood: "happy", title: "Matched on tested inputs", body: "Every tested record matched and nearly all mutants were caught." };
}

export default function Evidence({ p, dec }: { p: Paragraph; dec: Decision | undefined }) {
  const r = p.records;
  const pct = r.total ? (r.matched / r.total) * 100 : 0;
  const mk = p.mutants.total ? (p.mutants.killed / p.mutants.total) * 100 : 0;
  const v = verdict(p, dec);
  const bad = r.mismatched > 0;

  return (
    <section className={s.evidence} aria-labelledby="ev-title" id="evidence">
      <h2 id="ev-title" className={s.secTitle}>Evidence <span>from {MOCK.program.runs} runs, GnuCOBOL {MOCK.program.gnucobol}</span></h2>

      <div className={s.evGrid}>
        <div className={`${s.evCard} ${s.verdict} ${bad && !dec ? s.verdictBad : ""}`}>
          <Mascot character="pie" mood={v.mood} size={68} className={s.verdictMascot} />
          <div>
            <p className={s.kicker}>Verdict</p>
            <p className={s.verdictTitle}>{v.title}</p>
            <p className={s.verdictBody}>{v.body}</p>
          </div>
        </div>

        <div className={s.evCard}>
          <p className={s.kicker}>Records matched</p>
          <p className={s.big}>{r.matched.toLocaleString("en-US")}<small> / {r.total.toLocaleString("en-US")}</small></p>
          <div className={s.meter} role="img" aria-label={`${pct.toFixed(1)} percent of records matched`}>
            <i className={bad ? s.meterBad : ""} style={{ width: `${pct}%` }} />
          </div>
          <p className={s.sub}>{bad ? `${r.mismatched} mismatched` : "No mismatches"}</p>
        </div>

        <div className={s.evCard}>
          <p className={s.kicker}>Mutants killed</p>
          <p className={s.big}>{p.mutants.killed}<small> / {p.mutants.total}</small></p>
          <div className={s.pips} role="img" aria-label={`${p.mutants.killed} of ${p.mutants.total} mutants killed`}>
            {Array.from({ length: p.mutants.total }, (_, i) => <i key={i} className={i < p.mutants.killed ? s.pipOn : ""} />)}
          </div>
          <p className={s.sub}>{Math.round(mk)}% of injected bugs caught by the tests</p>
        </div>

        <div className={s.evCard}>
          <p className={s.kicker}>Trust</p>
          <p className={s.trustRow}><span className={`${s.chip} ${TRUST_CLASS[p.trust]}`}>{p.trust}</span></p>
          <p className={s.sub}>{MOCK.trustLabels[p.trust]}</p>
        </div>
      </div>

      <div className={`${s.evCard} ${s.tableCard}`}>
        <div className={s.tableHead}>
          <p className={s.kicker}>Mismatched records</p>
          {bad && <span className={`${s.chip} ${s.cRed}`}>showing {p.diffs.length} of {r.mismatched}</span>}
        </div>
        {!p.diffs.length ? (
          <p className={s.empty}>No mismatched records on the {r.total.toLocaleString("en-US")} tested inputs.</p>
        ) : (
          <>
            <div className={s.dtWrap}>
              <table className={s.dt}>
                <caption className={s.srOnly}>Mismatched records for {p.name}</caption>
                <thead>
                  <tr><th scope="col">Record</th><th scope="col">Field</th><th scope="col">COBOL</th><th scope="col">Python</th><th scope="col">Likely cause</th></tr>
                </thead>
                <tbody>
                  {p.diffs.map((d) => {
                    const k = lcsKeep(d.cobol, d.python);
                    return (
                      <tr key={`${d.rec}-${d.field}`}>
                        <td data-label="Record" className={s.mono}>#{d.rec}</td>
                        <td data-label="Field" className={s.mono}>{d.field}</td>
                        <td data-label="COBOL" className={`${s.mono} ${s.val}`}><Marked text={d.cobol} keep={k.a} /></td>
                        <td data-label="Python" className={`${s.mono} ${s.val}`}><Marked text={d.python} keep={k.b} /></td>
                        <td data-label="Likely cause" className={s.note}>{d.note}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <p className={s.legend}><mark>0</mark> characters that differ between the two outputs</p>
          </>
        )}
      </div>
    </section>
  );
}
