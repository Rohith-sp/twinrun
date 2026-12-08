"use client";

import { useEffect, useState } from "react";
import Mascot from "@/components/Mascot";
import styles from "@/app/landing.module.css";

/* Full-viewport hero: big Cob left, big Pie right, centered column between.
   One mood change: thinking -> happy when the parity tag lands in the pill. */
export default function HeroStage({ head, actions }: { head: React.ReactNode; actions: React.ReactNode }) {
  const [matched, setMatched] = useState(false);
  const [happy, setHappy] = useState(false);

  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const timers: number[] = [];
    timers.push(
      window.setTimeout(() => {
        setMatched(true);
        timers.push(window.setTimeout(() => setHappy(true), reduce ? 0 : 450));
      }, reduce ? 0 : 1600),
    );
    return () => timers.forEach((t) => window.clearTimeout(t));
  }, []);

  const mood = happy ? "happy" : "thinking";
  return (
    <div className={styles.stage} data-hero="">
      <div className={styles.cob}>
        <div className={styles.floatL}><Mascot character="cob" mood={mood} size={240} /></div>
      </div>
      <div className={styles.center}>
        {head}
        <p className={styles.pill} aria-label="Illustrative example: COBOL and Python lines, parity on tested inputs">
          <code>COMPUTE INT = BAL * RATE</code>
          <span className={styles.vs}>vs</span>
          <code>interest = round(bal * rate, 2)</code>
          <span className={styles.ok} data-in={matched ? "" : undefined}>
            <svg width="14" height="14" viewBox="0 0 18 18" aria-hidden="true"><circle cx="9" cy="9" r="9" fill="currentColor" /><path d="M5 9.4l2.6 2.6L13 6.6" fill="none" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
            parity on tested inputs
          </span>
        </p>
        {actions}
      </div>
      <div className={styles.pie}>
        <div className={styles.floatR}><Mascot character="pie" mood={mood} size={240} /></div>
      </div>
    </div>
  );
}
