import type { Metadata } from "next";
import Link from "next/link";
import Mascot from "@/components/Mascot";
import s from "./how.module.css";

export const metadata: Metadata = { title: "How TwinRun works" };

const STAGES = [
  { n: "1", name: "Analyze", who: "Deterministic", what: "Parse the COBOL program and copybooks. Build the paragraph table, the PERFORM call graph and a hazard map.", out: "AST, call graph, hazard sites" },
  { n: "2", name: "Generate inputs", who: "Model", what: "Propose test records. Each one is validated against the copybook layout, then frozen and hashed.", out: "Frozen input corpus" },
  { n: "3", name: "Translate", who: "Model", what: "Convert one paragraph at a time, in dependency order, onto a small runtime library that holds COBOL data semantics.", out: "Python per paragraph" },
  { n: "4", name: "Differential run", who: "Deterministic", what: "GnuCOBOL runs the original as the oracle. The Python runs on the same records. Outputs are compared record by record.", out: "Matches and mismatches" },
  { n: "5", name: "Mutation check", who: "Deterministic", what: "Inject small bugs into the Python and see whether the tests catch them. Weak tests are reported, not hidden.", out: "Mutants killed / total" },
  { n: "6", name: "Classify", who: "Deterministic", what: "Turn the evidence into a verdict and a trust label for each paragraph.", out: "Verdict, trust label" },
  { n: "7", name: "Repair loop", who: "Model", what: "On a mismatch, ask for a fix with the failing records attached. Bounded number of tries.", out: "Revised Python" },
  { n: "8", name: "Review", who: "Human", what: "Accept, edit or reject each paragraph, with the evidence next to the code.", out: "Decision log" },
  { n: "9", name: "Evidence pack", who: "Deterministic", what: "Export the report, decision log, per-record ledger and provenance.", out: "Downloadable pack" },
] as const;

const HAZARDS = [
  ["ROUNDED", "Banker's rounding or float error instead of COBOL's round half up"],
  ["TRUNC", "Python keeps digits that COBOL truncates"],
  ["PACKED", "COMP-3 encoding and sign nibble errors"],
  ["BINARY", "Binary fields that truncate to their PIC digits, not to the machine word"],
  ["SIGN", "Sign dropped or flipped on moves"],
  ["DATE", "Two-digit years and calendar handling"],
  ["FILE_STATUS", "Different behaviour on error paths"],
  ["REDEFINES", "Aliased storage that must share bytes, not separate values"],
  ["SIZE_ERROR", "ON SIZE ERROR and overflow paths that silently differ"],
  ["STRING", "STRING / UNSTRING overflow and pointer behaviour"],
] as const;

export default function How() {
  return (
    <main className={s.page}>
      <header className={s.head}>
        <div className={s.mascots} aria-hidden="true"><Mascot character="cob" mood="thinking" size={120} decorative /><Mascot character="pie" mood="proud" size={120} decorative /></div>
        <p className={s.label}>How it works</p>
        <h1>A translation is a proposal. The run is the evidence.</h1>
        <p className={s.lede}>TwinRun never asks a model whether the code is right. It runs the COBOL original and the Python translation on the same inputs, compares every output record, and shows a person the result.</p>
      </header>

      <section aria-labelledby="pipe">
        <h2 id="pipe">The pipeline</h2>
        <p className={s.sub}>Model steps produce proposals. Deterministic steps produce every verdict. Step 8 is a human decision.</p>
        <div className={s.tableWrap}>
          <table className={s.table}>
            <thead><tr><th>#</th><th>Stage</th><th>Done by</th><th>What happens</th><th>Produces</th></tr></thead>
            <tbody>
              {STAGES.map((x) => (
                <tr key={x.n}>
                  <td>{x.n}</td><td><b>{x.name}</b></td>
                  <td><span className={s.who} data-who={x.who}>{x.who}</span></td>
                  <td>{x.what}</td><td className={s.out}>{x.out}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className={s.two} aria-labelledby="haz">
        <div>
          <h2 id="haz">Where translations drift</h2>
          <p className={s.sub}>The analyzer marks COBOL constructs that commonly change behaviour when translated, so tests and reviewers look there first.</p>
          <ul className={s.haz}>
            {HAZARDS.map(([k, v]) => <li key={k}><code>{k}</code><span>{v}</span></li>)}
          </ul>
        </div>
        <div>
          <h2>What a verdict means</h2>
          <p className={s.sub}>Every claim is scoped to the inputs that were run.</p>
          <ul className={s.claims}>
            <li><b>Parity on tested inputs.</b> Same records in, same records out, across both runs.</li>
            <li><b>Not a proof of equivalence.</b> Inputs that were not run are not covered.</li>
            <li><b>Trust label.</b> Reflects how strong the tests are, including how many injected bugs they caught.</li>
            <li><b>No model-made verdicts.</b> Model output is only ever data that gets executed and checked.</li>
          </ul>
        </div>
      </section>

      <section className={s.cta}>
        <h2>See it on a sample program</h2>
        <p>Load the bundled sample or upload your own COBOL, then review each translated function.</p>
        <Link className="btn" href="/upload">Open the tool</Link>
      </section>
    </main>
  );
}
