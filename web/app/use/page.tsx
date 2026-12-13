import type { Metadata } from "next";
import Link from "next/link";
import Mascot from "@/components/Mascot";
import s from "../how/how.module.css";
import u from "./use.module.css";

export const metadata: Metadata = { title: "How to use TwinRun" };

export default function Use() {
  return (
    <main className={s.page}>
      <header className={s.head}>
        <div className={s.mascots} aria-hidden="true"><Mascot character="cob" mood="happy" size={120} decorative /><Mascot character="pie" mood="happy" size={120} decorative /></div>
        <p className={s.label}>How to use</p>
        <h1>From a COBOL file to a reviewed translation in four screens.</h1>
        <p className={s.lede}>You do not need a model key to try it. Load the bundled sample and replay a recorded translation, or upload your own public program.</p>
      </header>

      <section aria-labelledby="steps">
        <h2 id="steps">The tool, step by step</h2>
        <p className={s.sub}>The numbered bar at the top of each screen shows where you are.</p>
        <ol className={u.steps}>
          <li><div><h3>Upload</h3><p>Load the public sample, or choose one fixed-format COBOL file (.cbl, .cob, .cobol or .txt, up to 1 MB). Add its copybooks, keeping the filenames used by COPY. Add seed input files named as the program&apos;s SELECT / ASSIGN declarations expect. Tick the box confirming the source is public: translation may send it to a model gateway.</p></div></li>
          <li><div><h3>Analyze</h3><p>The server expands copybooks and lists paragraphs, data layout, calls, hazards and unsupported constructs. If a construct is unsupported, the run is refused rather than guessed at. These are review hints, not proof of parity.</p></div></li>
          <li><div><h3>Run</h3><p>Choose options: replay (the recorded translation, bundled sample only), generated boundary inputs, bounded repair, and mutation probes. Start the run. GnuCOBOL executes the original and Python executes the translation on the same inputs. Live translation needs a server with a model configured; otherwise use replay on the sample.</p></div></li>
          <li><div><h3>Review</h3><p>Pick each function in the list. See its Python, the record-level differences and its trust label. Accept, edit or reject it. Functions touching money, dates or signs ask for a sign-off with a typed reason. When every function has a decision, export the evidence pack.</p></div></li>
        </ol>
      </section>

      <section className={s.two} aria-labelledby="read">
        <div>
          <h2 id="read">Reading the results</h2>
          <ul className={u.notes}>
            <li><b>Matched / total.</b> Output records identical between the COBOL and Python runs, on the inputs that were run.</li>
            <li><b>Mismatches.</b> Each lists the field, the COBOL value and the Python value. Start here.</li>
            <li><b>Trust label.</b> Reflects test strength, including how many injected bugs the tests caught.</li>
            <li><b>Review complete.</b> Every function has a decision. It does not mean every function was accepted.</li>
          </ul>
        </div>
        <div>
          <h2>The dashboard</h2>
          <p className={s.sub}>The <Link href="/dashboard">dashboard</Link> shows recorded evaluation runs as a job-style walkthrough, one step at a time, with condition codes and artifacts. Its live panel lets you run your own program with your own provider key. The key is sent with that run only and is not stored on the server.</p>
          <p className={s.sub}>Only public source belongs in the hosted demo. Keep proprietary programs off it.</p>
        </div>
      </section>

      <section className={s.cta}>
        <h2>Ready to try it?</h2>
        <p>Start with the bundled sample, then try your own public program.</p>
        <Link className="btn" href="/upload">Open the tool</Link>
      </section>
    </main>
  );
}
