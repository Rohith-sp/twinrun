import Link from "next/link";
import styles from "./landing.module.css";
import HeroStage from "@/components/landing/HeroStage";
import DemoPlayer from "@/components/landing/DemoPlayer";
import ScrollFX from "@/components/landing/ScrollFX";
import Mascot from "@/components/Mascot";
import type { CSSProperties } from "react";

const GITHUB = "https://github.com/Rohith-sp/twinrun";

function LogoMark() {
  return (
    <svg className={styles.logoMark} viewBox="0 0 40 40" aria-hidden="true">
      <rect x="3" y="6" width="14" height="28" rx="7" fill="#1a6bff" />
      <rect x="23" y="6" width="14" height="28" rx="7" fill="#0a4fd6" opacity=".55" />
    </svg>
  );
}

const FEATURES = [
  { t: "Paragraph-by-paragraph translation", d: "Gemini converts one COBOL paragraph at a time, in dependency order, onto a runtime library that holds COBOL data rules.", s: "demo" },
  { t: "Record-by-record diff", d: "GnuCOBOL output and Python output compared per record, with the field, expected value and actual value for each difference.", s: "demo" },
  { t: "Mutation check", d: "Small bugs are injected into the Python to see whether the tests notice. Surviving mutants lower the trust label.", s: "demo" },
  { t: "Trust labels", d: "Each paragraph gets a label from fixed rules over the run evidence. No model decides a verdict.", s: "demo" },
  { t: "Human review", d: "Accept, edit or reject each function with the evidence beside the code. Decisions are logged.", s: "demo" },
  { t: "Evidence pack", d: "Export the report, decision log and per-record results as one downloadable pack.", s: "demo" },
  { t: "Hazard map", d: "The analyzer flags rounding, truncation, packed fields, signs, dates and error paths before translation.", s: "planned" },
  { t: "Sensitive-function sign-off", d: "Functions touching money, dates or sign handling need an explicit sign-off and a typed reason.", s: "planned" },
  { t: "Bounded repair loop", d: "On a mismatch, Gemini proposes a fix. A fix counts only if it passes both checks again, within a retry limit.", s: "planned" },
  { t: "Run ledger and replay", d: "Every run, retry and failure is logged. Recorded runs can be replayed without a network and are labelled as such.", s: "planned" },
] as const;

const rv = { className: styles.reveal, "data-reveal": "" } as const;
const wi = (i: number) => ({ className: styles.w, style: { "--i": i } as CSSProperties });
const si = (i: number) => ({ style: { "--i": i } as CSSProperties });

export default function Home() {
  return (
    <>
      <ScrollFX />
      <div className={styles.progress} data-progress="" aria-hidden="true" />
      <a className={styles.skip} href="#main">Skip to content</a>
      <div >

        <main id="main">
          <header className={styles.hero}>
            <HeroStage
              head={<>
                <p className={styles.eyebrow}>COBOL to Python, with receipts</p>
                <h1 className={styles.h1}><span {...wi(0)}>Don&apos;t</span> <span {...wi(1)}>trust</span> <span {...wi(2)}>the</span> <span {...wi(3)}>translation.</span> <span {...wi(4)}><em>Run</em></span> <span {...wi(5)}>it</span> <span {...wi(6)}>twice.</span></h1>
                <p className={styles.lede}>An LLM translates your COBOL batch program. GnuCOBOL runs the original. TwinRun runs both on the same inputs and shows you every record where they disagree.</p>
              </>}
              actions={<>
                <div className={styles.cta}>
                  <Link className="btn" href="/upload">Try the tool</Link>
                  <Link className="btn ghost" href="/how">See how it works</Link>
                </div>
                <p className={styles.fine}>Start with the public sample or upload public COBOL. The walkthrough below uses illustrative data.</p>
              </>}
            />
            <ul className={styles.points}>
              <li>Paragraph-by-paragraph translation</li>
              <li>Parity on tested inputs</li>
              <li>Human accepts every function</li>
            </ul>
          </header>
        </main>
      </div>

      <section className={`${styles.block} ${styles.wrap}`} id="how">
        <p className={`${styles.label} ${styles.reveal}`} data-reveal="">How it works</p>
        <h2 {...rv} className={`${styles.h2} ${styles.reveal}`}>Five steps from legacy source to a reviewable verdict.</h2>
        <ol className={styles.steps} data-steps="">
          <li {...si(0)}><h3>Parse</h3><p>Split the COBOL program into paragraphs so each unit can be checked on its own.</p></li>
          <li {...si(1)}><h3>Translate</h3><p>Gemini drafts Python for each paragraph, keeping the original structure.</p></li>
          <li {...si(2)}><h3>Run both</h3><p>GnuCOBOL executes the original and Python executes the translation, on the same input records.</p></li>
          <li {...si(3)}><h3>Diff</h3><p>Every output record is compared. Matches pass, mismatches are listed with both values.</p></li>
          <li {...si(4)}><h3>Review</h3><p>You accept, edit or reject each paragraph. Nothing ships without a human decision.</p></li>
        </ol>
      </section>

      <section className={`${styles.block} ${styles.wrap}`} id="demo">
        <div {...rv}>
          <h2 className={styles.h2}>See a run, start to finish</h2>
          <p style={{ color: "var(--muted)", margin: "12px 0 28px" }}>A short walkthrough with illustrative data. Pause it or jump to a step.</p>
        </div>
        <div {...rv}><DemoPlayer /></div>
      </section>

      <section className={`${styles.block} ${styles.preview}`} id="preview">
        <div className={`${styles.wrap} ${styles["pv-grid"]}`}>
          <div className={`${styles.paneL} ${styles.reveal}`} data-reveal="">
            <p className={styles.label}>The split diff</p>
            <h2 className={styles.h2}>See the exact record where the twins part ways.</h2>
            <ul className={styles["pv-list"]}>
              <li><span><b>Side by side.</b> Original and translation, aligned by paragraph.</span></li>
              <li><span><b>Evidence, not vibes.</b> Records matched, records mismatched, and mutation tests that check the tests.</span></li>
              <li><span><b>A note on every mismatch.</b> Likely cause, so review starts with a hint.</span></li>
            </ul>
          </div>
          <div className={`card ${styles.diff} ${styles.paneR} ${styles.reveal}`} data-reveal="" data-converge="" aria-label="Example mismatch, illustrative">
            <div className={styles["diff-head"]}><span>Record 0412 <i>COBOL</i></span><span>Record 0412 <i>Python</i></span></div>
            <div className={styles.row}><div>ACCT   0004412</div><div>ACCT   0004412</div></div>
            <div className={`${styles.row} ${styles.bad}`} data-pulse=""><div>FEE    <span className={styles.k}>12.35</span></div><div>FEE    <span className={styles.k}>12.34</span></div></div>
            <div className={styles.row}><div>STATUS ACTIVE</div><div>STATUS ACTIVE</div></div>
            <p className={styles.note}>Illustrative: COBOL rounds a half-cent up, Python rounds to even. A reviewer would fix the rounding and re-run.</p>
          </div>
        </div>
      </section>

      <section className={`${styles.block} ${styles.wrap}`} id="features">
        <p className={`${styles.label} ${styles.reveal}`} data-reveal="">Features</p>
        <h2 {...rv} className={`${styles.h2} ${styles.reveal}`}>Everything around the diff.</h2>
        <p style={{ color: "var(--muted)", margin: "12px 0 32px", maxWidth: "62ch" }}>Demo means the feature is shown in the tool on sample data. Planned means it is designed in the PRD and not built yet.</p>
        <ul className={styles.feats}>
          {FEATURES.map((f) => (
            <li key={f.t} className="card">
              <span className={`badge ${f.s === "demo" ? "green" : "amber"}`}>{f.s === "demo" ? "Demo" : "Planned"}</span>
              <h3>{f.t}</h3>
              <p>{f.d}</p>
            </li>
          ))}
        </ul>
        <p style={{ marginTop: 24 }}><Link href="/how">See the full pipeline</Link></p>
      </section>

      <section className={`${styles.block} ${styles.wrap}`} id="claims">
        <p className={`${styles.label} ${styles.reveal}`} data-reveal="">Honest scope</p>
        <h2 className={`${styles.h2} ${styles.reveal}`} data-reveal="">What TwinRun claims, and what it does not.</h2>
        <div className={styles.claims}>
          <div className={`card ${styles.yes} ${styles.reveal}`} data-reveal="">
            <h3>We claim</h3>
            <ul>
              <li>Parity on tested inputs: same records in, same records out, across both runs.</li>
              <li>A per-record diff you can read and audit.</li>
              <li>A human reviews every paragraph before it is accepted.</li>
            </ul>
          </div>
          <div className={`card ${styles.no} ${styles.reveal}`} data-reveal="" {...si(1)}>
            <h3>We do not claim</h3>
            <ul>
              <li>That the Python is equivalent to the COBOL on inputs we did not run.</li>
              <li>That the translation is proven correct.</li>
              <li>That review can be skipped.</li>
            </ul>
          </div>
        </div>
      </section>

      <div className={`${styles.closing} ${styles.wrap} ${styles.reveal}`} data-reveal="">
        <div className={styles.duo} aria-hidden="true">
          <Mascot character="cob" mood="proud" size={64} />
          <Mascot character="pie" mood="proud" size={64} />
        </div>
        <h2 className={styles.h2}>Try the review flow.</h2>
        <Link className="btn" href="/upload">Try the tool</Link>
      </div>

      <footer className={styles.footer}>
        <div className={styles.wrap}>
          <Link className={styles.footerLogo} href="/"><LogoMark />TwinRun</Link>
          <span>COBOL translated, then checked by running both.</span>
          <nav aria-label="Footer"><Link href="/upload">Tool</Link><a href={GITHUB}>GitHub</a></nav>
        </div>
      </footer>
    </>
  );
}
