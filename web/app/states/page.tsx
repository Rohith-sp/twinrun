import Link from "next/link";
import Mascot from "@/components/Mascot";
import styles from "./states.module.css";

export const metadata = { title: "TwinRun: states" };

import { STATE_MOODS, type Mood } from "@/lib/moods";

function State({ title, text, cob, pie, children }: { title: string; text: string; cob: Mood; pie: Mood | null; children?: React.ReactNode }) {
  return (
    <section className={`card ${styles.state}`}>
      <div className={styles.pair}>
        <Mascot character="cob" mood={cob} size={100} />
        {pie && <Mascot character="pie" mood={pie} size={100} />}
      </div>
      <h2>{title}</h2>
      <p>{text}</p>
      {children}
    </section>
  );
}

export default function StatesPage() {
  return (
    <>
      <main className={styles.main}>
        <h1>Every state has a face</h1>
        <p className={styles.lede}>Cob (the COBOL original) and Pie (the Python translation) react to what the app is doing. Pie appears only once Python exists. Move your cursor around.</p>
        <div className={styles.grid}>
          <State title="No program yet" text="Drop a COBOL batch program to start the first run." {...STATE_MOODS.empty}>
            <div className={styles.drop}>Drag a .cbl file here, or choose a file</div>
            <button className="btn sm" type="button">Choose file</button>
          </State>
          <State title="Translating paragraph 3 of 5" text="The model drafts the Python. GnuCOBOL runs the original." {...STATE_MOODS.translating}>
            <div className={styles.bar} role="progressbar" aria-label="Translating"><i /></div>
          </State>
          <State title="The run failed" text="GnuCOBOL could not compile the program. Check the error and try again." {...STATE_MOODS.compileFailed}>
            <span className="badge red">Compile error</span>
            <button className="btn ghost sm" type="button">Try again</button>
          </State>
          <State title="All functions reviewed" text="Every paragraph has a decision. Export the evidence pack." {...STATE_MOODS.reviewed}>
            <span className="badge green">Parity on tested inputs</span>
            <Link className="btn sm" href="/review">Back to review</Link>
          </State>
        </div>
      </main>
    </>
  );
}
