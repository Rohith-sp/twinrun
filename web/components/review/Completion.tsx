import Link from "next/link";
import type { RefObject } from "react";
import Mascot from "@/components/Mascot";
import { MOCK } from "@/lib/mock";
import s from "@/app/review/review.module.css";

interface Props {
  c: { accepted: number; edited: number; rejected: number };
  headingRef: RefObject<HTMLHeadingElement | null>;
  copied: boolean;
  onDownload: () => void;
  onCopy: () => void;
  onRestart: () => void;
  onDismiss: () => void;
}

export default function Completion({ c, headingRef, copied, onDownload, onCopy, onRestart, onDismiss }: Props) {
  return (
    <section className={s.done} aria-labelledby="done-title">
      <div className={s.donePair} aria-hidden="true">
        <Mascot character="cob" mood="proud" size={92} />
        <Mascot character="pie" mood="proud" size={92} />
      </div>
      <div className={s.doneBody}>
        <p className={s.kicker}>Review complete</p>
        <h2 id="done-title" ref={headingRef} tabIndex={-1} className={s.doneTitle}>
          Every paragraph of {MOCK.program.name} has a decision
        </h2>
        <ul className={s.tally}>
          <li><b className={s.tGreen}>{c.accepted}</b> accepted</li>
          <li><b className={s.tBlue}>{c.edited}</b> edited</li>
          <li><b className={s.tRed}>{c.rejected}</b> rejected</li>
        </ul>
        <p className={s.claimLine}>{MOCK.claim}</p>
        <div className={s.doneActions}>
          <button type="button" className="btn sm" onClick={onDownload}>Download evidence pack</button>
          <button type="button" className="btn sm ghost" onClick={onCopy}>{copied ? "Copied" : "Copy summary"}</button>
          <Link href="/" className="btn sm ghost">Back to home</Link>
          <button type="button" className={`btn sm ghost ${s.quiet}`} onClick={onRestart}>Start over</button>
        </div>
      </div>
      <button type="button" className={s.doneClose} onClick={onDismiss} aria-label="Hide summary and keep reviewing">
        <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M5 5l10 10M15 5 5 15" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" /></svg>
      </button>
    </section>
  );
}
