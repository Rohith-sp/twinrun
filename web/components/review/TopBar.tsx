import Link from "next/link";
import s from "@/app/review/review.module.css";

const STEPS = ["Upload", "Analyze", "Run", "Review", "Evidence"] as const;
const HREF: Record<string, string> = { Upload: "/upload", Analyze: "/analyze", Run: "/run" };

export default function TopBar({ complete, onExport }: { complete: boolean; onExport: () => void }) {
  const current = complete ? 4 : 3;
  return (
    <header className={s.top}>
      <div className={s.topInner}>
        <nav aria-label="Pipeline steps" className={s.stepsNav}>
          <ol className={s.steps}>
            {STEPS.map((st, i) => {
              const state = i < current ? "done" : i === current ? "current" : "todo";
              const inner = (
                <>
                  <span className={s.stepDot} aria-hidden="true">{state === "done" ? "✓" : i + 1}</span>
                  <span className={s.stepLabel}>{st}</span>
                  {state === "done" && <span className={s.srOnly}> (done)</span>}
                </>
              );
              return (
                <li key={st} className={s.step} data-state={state} aria-current={state === "current" ? "step" : undefined}>
                  {st === "Evidence" ? <a href="#evidence" className={s.stepLink}>{inner}</a> : HREF[st] ? <Link href={HREF[st]} className={s.stepLink}>{inner}</Link> : inner}
                </li>
              );
            })}
          </ol>
          <p className={s.stepsCompact}>Step {current + 1} of 5 <b>{STEPS[current]}</b></p>
        </nav>

        <div className={s.topLinks}>
          <button type="button" className={`btn sm ${s.exportBtn}`} onClick={onExport}>
            <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M10 3v9m0 0-3.5-3.5M10 12l3.5-3.5M4 15h12" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
            <span>Export<span className={s.hideSm}> evidence pack</span></span>
          </button>
        </div>
      </div>
    </header>
  );
}
