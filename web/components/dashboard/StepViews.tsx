"use client";

import { useEffect, useMemo, useState } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import type { Bundle, DataItem, DemoIndex, FunctionResult, LedgerRow, Mutant, RecordDiff } from "./types";
import type { StepId } from "./steps";
import { countRecords, subsetBlocked } from "./steps";
import { Bar, Code, Diff, Figures, Panel, RecordTable, RecordView, Tabs, TrustBadge, cx, leaves, pct, shortHash } from "./ui";
import { ModuleMap } from "./ModuleMap";
import { loadRecorded } from "./data";

type Ctx = { bundle: Bundle; index: DemoIndex | null; runKey: string | null; live: boolean; packHref?: string };

export function StepView({ step, ctx }: { step: StepId; ctx: Ctx }) {
  switch (step) {
    case "analyze": return <Analyze {...ctx} />;
    case "corpus": return <Corpus {...ctx} />;
    case "oracle": return <Oracle {...ctx} />;
    case "translate": return <Translate {...ctx} />;
    case "diff": return <Execute {...ctx} split="train" />;
    case "holdout": return <Execute {...ctx} split="holdout" />;
    case "repair": return <Repair {...ctx} />;
    case "mutate": return <Mutate {...ctx} />;
    case "trust": return <TrustView {...ctx} />;
    case "evidence": return <Evidence {...ctx} />;
  }
}

/* ---------- STEP010 ANALYZE ---------- */
function Analyze({ bundle, index }: Ctx) {
  const a = bundle.analysis;
  if (!a) return <div className={s.empty}>This run has no analysis.</div>;
  const mod = bundle.label.module ? index?.modules[bundle.label.module] : undefined;
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[
        ["paragraphs", a.paragraphs.length], ["PERFORM edges", a.calls.length], ["fall-through edges", a.fallthrough.length],
        ["files", a.files.length], ["hazards found", a.hazards.length], ["unsupported", <span key="u" className={a.unsupported.length ? s.red : undefined}>{a.unsupported.length}</span>],
      ]} />
      {a.unsupported.length > 0 && (
        <Panel title={<span className={subsetBlocked(bundle) ? s.red : undefined}>{subsetBlocked(bundle) ? "Failed closed: constructs outside the supported subset" : "Translation subset warnings"}</span>}>
          <p className={s.note} style={{ marginTop: 0 }}>{subsetBlocked(bundle)
            ? "TwinRun refused translation. Each construct below needs an oracle-checked conformance test before its translator may accept it."
            : "These constructs are outside TwinRun's constrained translator. This baseline or supplied candidate can still be executed and compared with the COBOL oracle."}</p>
          <div className={s.tableWrap} style={{ marginTop: 10 }}>
            <table className={s.table}><thead><tr><th className={s.num}>line</th><th>construct</th><th>paragraph</th><th>reason</th></tr></thead>
              <tbody>{a.unsupported.map((u, i) => <tr key={i}><td className={s.num}>{u.line}</td><td className={s.code}>{u.construct}</td><td>{u.paragraph ?? "—"}</td><td>{u.reason}</td></tr>)}</tbody></table>
          </div>
        </Panel>
      )}
      <ModuleMap bundle={bundle} planted={mod?.planted_hazards ?? []} />
    </div>
  );
}

/* ---------- STEP020 CORPUS ---------- */
function Corpus({ bundle, index }: Ctx) {
  const [split, setSplit] = useState<"train" | "holdout">("train");
  const mod = bundle.label.module ? index?.modules[bundle.label.module] : undefined;
  const files = bundle.corpus[split]?.files ?? {};
  const names = Object.keys(files);
  const [file, setFile] = useState(names[0] ?? "");
  const current = files[file] ?? files[names[0]];
  const layout = bundle.analysis?.input_layouts?.[file || names[0]] ?? [];
  const records = (current?.text ?? "").split("\n").filter(Boolean);
  const seeds = mod ? Object.values(mod.seed_inputs).reduce((n, t) => n + t.split("\n").filter(Boolean).length, 0) : null;
  const train = countRecords(bundle, "train"), hold = countRecords(bundle, "holdout");
  if (!train) return <div className={s.empty}>No corpus was frozen: the job ended before this step.</div>;
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[
        ["hand-written seed records", seeds ?? "—"], ["generated from the layout", seeds != null ? train + hold - seeds : "—"],
        ["training inputs (repair may see)", train], ["held-out inputs (repair never sees)", hold],
      ]} />
      <p className={s.note} style={{ margin: 0 }}>
        Generation reads the record layout, not the model: zero, one unit, maximum, maximum minus one, halfway and powers of ten per field,
        literals harvested from the PROCEDURE DIVISION and their neighbours, then seeded random combinations. Every record is encoded by the runtime codec and validated against the layout.
      </p>
      <Panel title="Frozen corpus" extra={<span className={s.mono + " " + s.muted}>sha256 {shortHash(bundle.corpus[split]?.sha256 ?? bundle.provenance[split === "train" ? "corpus_sha256" : "holdout_sha256"] ?? null)}</span>}>
        <div className={s.row} style={{ marginBottom: 10 }}>
          <Tabs label="Split" value={split} onChange={setSplit} options={[["train", `Train · ${train}`], ["holdout", `Held out · ${hold}`]]} />
          {names.length > 1 && <select className={s.select} style={{ width: 200 }} value={file} onChange={(e) => setFile(e.target.value)}>{names.map((n) => <option key={n}>{n}</option>)}</select>}
        </div>
        <RecordTable records={records} layout={layout} highlight={split === "train" && seeds ? new Set(Array.from({ length: seeds }, (_, i) => i + 1)) : undefined} />
        {split === "train" && seeds ? <p className={s.note}>Highlighted rows are the {seeds} hand-written seed records; every other row was generated.</p> : null}
      </Panel>
    </div>
  );
}

/* ---------- STEP030 ORACLE ---------- */
function Oracle({ bundle }: Ctx) {
  const a = bundle.analysis;
  const o = bundle.outputs.train.oracle;
  const cov = bundle.result?.cobol_coverage;
  const [view, setView] = useState<"coverage" | "listing" | "output">("coverage");
  const hits = useMemo(() => mergeHits(bundle.trace.train, bundle.trace.holdout), [bundle]);
  if (!o) return <div className={s.empty}>The oracle did not run: the job ended before this step.</div>;
  const listing = a?.expanded_source ?? bundle.source ?? "";
  const lineHits = (i: number) => {
    const m = a?.source_map?.[i];
    const file = !m || m.file === "<source>" ? "module.cbl" : m.file.split("/").pop();
    return hits[`${file}:${m ? m.line : i + 1}`];
  };
  const executable = new Set<number>();
  Object.values(cov?.paragraphs ?? {}).forEach((p) => p.uncovered.forEach((u) => executable.add(u.line)));
  const outName = Object.keys(o.files)[0];
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[
        ["oracle status", <span key="s" className={o.status === "ok" ? s.okText : s.red}>{o.status}</span>], ["exit code", o.exit_code ?? "—"],
        ["COBOL statements executed", cov ? `${cov.covered}/${cov.total}` : "—"], ["statement coverage", cov ? pct(cov.ratio) : "—"],
      ]} />
      <div className={s.info}><code>cobc -x -ftraceall -I copybooks module.cbl</code> then run, inside <code>docker run --network=none --read-only --cap-drop=ALL --memory=256m --pids-limit=64</code>. The original source is compiled, not the analyzer&apos;s expansion, so an analyzer bug cannot make both sides agree.</div>
      <Tabs label="Oracle evidence" value={view} onChange={setView} options={[["coverage", "Coverage by paragraph"], ["listing", "Listing with execution counts"], ["output", "Oracle output"]]} />
      {view === "coverage" && cov && (
        <div className={s.tableWrap}>
          <table className={s.table}>
            <thead><tr><th>paragraph</th><th className={s.num}>executed</th><th style={{ width: "30%" }}>coverage</th><th>never executed</th></tr></thead>
            <tbody>{Object.entries(cov.paragraphs).map(([name, p]) => (
              <tr key={name}><td className={s.code}>{name}</td><td className={s.num}>{p.covered}/{p.total}</td>
                <td><Bar value={p.covered} total={p.total} tone={p.ratio < 1 ? "warn" : undefined} /></td>
                <td>{p.uncovered.length ? p.uncovered.map((u) => <div key={u.line} className={s.code}>{u.line}: {u.source}</div>) : <span className={s.muted}>—</span>}</td></tr>
            ))}</tbody>
          </table>
        </div>
      )}
      {view === "coverage" && cov && cov.covered < cov.total && <p className={s.note} style={{ margin: 0 }}>Unexecuted statements are typically file-status error paths that no input record can reach. They stay visible because that is exactly where a reviewer has to read the Python by hand.</p>}
      {view === "listing" && (
        <Panel title="Expanded source with oracle execution counts" flush>
          <pre className={s.codeBlock} style={{ maxHeight: 560 }}>
            {listing.split("\n").map((line, i) => {
              const n = lineHits(i);
              const miss = executable.has(i + 1);
              return <div key={i} className={cx(s.codeHits, miss && s.miss)}><span>{i + 1}</span><span>{n ? `${n}×` : miss ? "0×" : ""}</span><span>{line || " "}</span></div>;
            })}
          </pre>
        </Panel>
      )}
      {view === "output" && (
        <Panel title={outName ? `${outName} written by the COBOL program` : "stdout"} flush>
          <Code text={(outName ? o.files[outName].text : o.stdout.text) || "(empty)"} maxHeight={480} />
        </Panel>
      )}
    </div>
  );
}

function mergeHits(...maps: (Record<string, number> | null)[]) {
  const out: Record<string, number> = {};
  for (const m of maps) for (const [k, v] of Object.entries(m ?? {})) out[k] = (out[k] ?? 0) + v;
  return out;
}

/* ---------- STEP040 TRANSLATE ---------- */
function Translate({ bundle }: Ctx) {
  const fns = bundle.result?.functions ?? [];
  const [sel, setSel] = useState(fns[0]?.id ?? "");
  const [view, setView] = useState<"pairs" | "program" | "calls">("pairs");
  const calls = bundle.ledger.filter((r) => r.stage === "translate" && r.prompt_hash);
  const fn = fns.find((f) => f.id === sel) ?? fns[0];
  if (!bundle.translation.program) {
    return <div className={s.empty}>No translation was accepted. {bundle.error ? <><br /><span className={s.red}>{bundle.error}</span></> : null}</div>;
  }
  const whole = calls.length === 1 && calls[0].unit !== undefined && fns.length > 1 && !fns.some((f) => calls[0].unit === f.name);
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[["model", bundle.config.model ?? "—"], ["model calls", calls.length], ["granularity", whole ? "whole program" : "per paragraph"], ["Python lines", bundle.translation.program.split("\n").length]]} />
      <Tabs label="Translation" value={view} onChange={setView} options={[["pairs", "COBOL ↔ Python by paragraph"], ["program", "Assembled program"], ["calls", `Model calls · ${calls.length}`]]} />
      {view === "pairs" && fn && (
        <>
          <div className={s.row}>
            <label className={s.field} style={{ minWidth: 260 }}><span>Paragraph</span>
              <select className={s.select} value={fn.id} onChange={(e) => setSel(e.target.value)}>{fns.map((f) => <option key={f.id} value={f.id}>{f.name} · lines {f.source_lines[0]}–{f.source_lines[1]}</option>)}</select>
            </label>
            <TrustBadge trust={fn.trust} />
          </div>
          <div className={s.grid2}>
            <Panel title={`COBOL · ${fn.name}`} flush><Code text={fn.cobol} first={fn.source_lines[0]} /></Panel>
            <Panel title={`Python · ${fn.id}()`} flush><Code text={fn.python} /></Panel>
          </div>
          {fn.assumptions?.length > 0 && <Panel title="Assumptions the model declared"><ul style={{ margin: 0, paddingLeft: 20 }}>{fn.assumptions.map((x, i) => <li key={i}>{x}</li>)}</ul></Panel>}
        </>
      )}
      {view === "program" && <Panel title="translation/program.py" flush><Code text={bundle.translation.program} maxHeight={640} /></Panel>}
      {view === "calls" && <LedgerTable rows={calls} />}
    </div>
  );
}

/* ---------- STEP050/060 EXECUTE + HOLDOUT ---------- */
function Execute({ bundle, split }: Ctx & { split: "train" | "holdout" }) {
  const cmp = bundle.diff[split];
  const out = bundle.outputs[split];
  const outputs = Object.entries(cmp?.outputs ?? {}).filter(([, v]) => v.total > 0 || v.differences.length || v.missing);
  const [name, setName] = useState(outputs[0]?.[0] ?? "stdout");
  const [selected, setSelected] = useState(0);
  const [view, setView] = useState<"records" | "file">("records");
  if (!cmp || !out.oracle || !out.python) return <div className={s.empty}>{split === "holdout" ? "This run has no held-out split." : "Execution did not run: the job ended before this step."}</div>;
  const current = cmp.outputs[name] ?? outputs[0]?.[1];
  const diffs = current?.differences ?? [];
  const layout = leaves(bundle.analysis?.files.find((f) => f.assign.replace(/["']/g, "") === name)?.layout);
  const rec: RecordDiff | undefined = diffs[selected];
  const text = (side: "oracle" | "python") => (name === "stdout" ? out[side]!.stdout.text : out[side]!.files[name]?.text ?? "");
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[
        ["records identical", <span key="m" className={cmp.parity ? s.okText : s.red}>{cmp.matched}/{cmp.total}</span>],
        ["records differing", <span key="d" className={cmp.total - cmp.matched ? s.red : undefined}>{cmp.total - cmp.matched}</span>],
        ["COBOL exit", `${out.oracle.status} · ${out.oracle.exit_code ?? "—"}`], ["Python exit", `${out.python.status} · ${out.python.exit_code ?? "—"}`],
      ]} />
      {split === "holdout" && <p className={s.note} style={{ margin: 0 }}>These records never reached a repair prompt. Passing here means a fix generalised instead of special-casing the training records.</p>}
      <div className={s.row}>
        {outputs.length > 1 && <Tabs label="Output" value={name} onChange={(v) => { setName(v); setSelected(0); }} options={outputs.map(([n, v]) => [n, `${n} · ${v.matched}/${v.total}`])} />}
        <Tabs label="View" value={view} onChange={setView} options={[["records", `Differing records · ${diffs.length}`], ["file", "Whole output, COBOL vs Python"]]} />
      </div>
      {view === "records" && (diffs.length === 0
        ? <div className={s.empty}>Every record in <code>{name}</code> is byte-identical between COBOL and Python.</div>
        : (
          <>
            {rec && (
              <Panel title={`Record ${rec.record}`} extra={<span className={s.muted}>{rec.fields?.map((f) => f.field).join(", ") || "whole record"}</span>}>
                <RecordView expected={rec.expected} actual={rec.actual} layout={layout} />
              </Panel>
            )}
            <div className={s.tableWrap}>
              <table className={s.table}>
                <thead><tr><th className={s.num}>record</th><th>field</th><th>COBOL (oracle)</th><th>Python</th></tr></thead>
                <tbody>{diffs.map((d, i) => (
                  <tr key={i} className={s.clickable} aria-selected={i === selected} onClick={() => setSelected(i)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSelected(i)}>
                    <td className={s.num}>{d.record}</td>
                    <td className={s.code}>{d.fields?.map((f) => f.field).join("\n") || "—"}</td>
                    <td className={s.code}>{d.fields?.map((f) => f.expected).join("\n") || d.expected}</td>
                    <td className={cx(s.code, s.red)}>{d.fields?.map((f) => f.actual).join("\n") || d.actual}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </>
        ))}
      {view === "file" && <Panel title={`${name}: − COBOL, + Python`} flush><Diff left={text("oracle")} right={text("python")} context={2} /></Panel>}
    </div>
  );
}

/* ---------- STEP070 REPAIR ---------- */
function Repair({ bundle, runKey }: Ctx) {
  const rows = bundle.ledger.filter((r) => r.stage === "repair");
  const label = bundle.label;
  const beforeKey = runKey && label.config === "B1" ? `${label.module}.B0.${label.seed}` : null;
  const [before, setBefore] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    if (beforeKey) loadRecorded(beforeKey).then((b) => live && setBefore(b.translation.program)).catch(() => live && setBefore(null));
    return () => { live = false; };
  }, [beforeKey]);
  const firstDiff = bundle.ledger.find((r) => r.stage === "diff" && r.status === "failed");
  if (!rows.length) {
    const differs = bundle.diff.train && !bundle.diff.train.parity;
    return <div className={s.empty}>{differs ? "Records differ, but this configuration has no repair loop (B0 and TwinRun-no-repair stop here)." : "No repair needed: the first translation already matched the oracle on every training record."}</div>;
  }
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[["first diff", firstDiff ? <span key="f" className={s.red}>failed</span> : "ok"], ["repair calls", rows.filter((r) => r.prompt_hash).length], ["after repair", bundle.diff.train?.parity ? <span key="p" className={s.okText}>parity</span> : <span key="p" className={s.red}>differs</span>], ["held out after repair", bundle.diff.holdout ? `${bundle.diff.holdout.matched}/${bundle.diff.holdout.total}` : "—"]]} />
      <p className={s.note} style={{ margin: 0 }}>The repair prompt carries the expanded source, the failing <em>training</em> records and the oracle&apos;s expected fields. The repaired program then goes through every gate again, and is judged on held-out records it never saw.</p>
      {beforeKey && (before
        ? <Panel title="What repair changed: − one-shot translation (B0, same model sample), + repaired" flush><Diff left={before} right={bundle.translation.program ?? ""} /></Panel>
        : <div className={s.info}>Loading the pre-repair translation from {beforeKey}…</div>)}
      {!beforeKey && <div className={s.info}>The pre-repair program is replaced in the run directory; the ledger below records each repair call and its outcome.</div>}
      <LedgerTable rows={rows} />
    </div>
  );
}

/* ---------- STEP080 MUTATE ---------- */
function Mutate({ bundle }: Ctx) {
  const m = bundle.mutation;
  const [sel, setSel] = useState<string | null>(m?.mutants.find((x) => x.status !== "killed")?.id ?? m?.mutants[0]?.id ?? null);
  if (!m || !m.total) return <div className={s.empty}>Mutation testing did not run for this configuration.</div>;
  const mutant = m.mutants.find((x) => x.id === sel);
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Figures items={[["mutants", m.total], ["killed", <span key="k" className={s.okText}>{m.killed}</span>], ["survived", <span key="s" className={m.total - m.killed - m.invalid ? s.red : undefined}>{m.total - m.killed - m.invalid}</span>], ["invalid", m.invalid]]} />
      <p className={s.note} style={{ margin: 0 }}>{m.limits} A survivor means the corpus does not exercise that line well enough to notice a bug in it, so its paragraph cannot be labelled TESTED.</p>
      <div className={s.grid2}>
        <div className={s.tableWrap}>
          <table className={s.table}>
            <thead><tr><th>mutant</th><th>operator</th><th>function</th><th className={s.num}>line</th><th>result</th></tr></thead>
            <tbody>{m.mutants.map((x: Mutant) => (
              <tr key={x.id} className={s.clickable} aria-selected={x.id === sel} onClick={() => setSel(x.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(x.id)}>
                <td className={s.code}>{x.id}</td><td>{x.operator.replaceAll("_", " ")}</td><td className={s.code}>{x.function}</td><td className={s.num}>{x.line}</td>
                <td className={x.status === "killed" ? s.okText : s.red}>{x.status}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <Panel title={mutant ? `${mutant.id}: ${mutant.operator.replaceAll("_", " ")} in ${mutant.function}()` : "Pick a mutant"} flush>
          {mutant?.diff ? <UnifiedDiff text={mutant.diff} /> : <div className={s.empty}>No change recorded.</div>}
        </Panel>
      </div>
    </div>
  );
}

function UnifiedDiff({ text }: { text: string }) {
  return (
    <pre className={s.codeBlock}>
      {text.split("\n").filter((l) => !l.startsWith("---") && !l.startsWith("+++")).map((l, i) => (
        l.startsWith("@@") ? <div key={i} className={s.diffSkip}>{l}</div>
          : <div key={i} className={cx(s.diffLine, l.startsWith("+") && s.diffAdd, l.startsWith("-") && s.diffDel)}><span /><span /><span>{l[0] === "+" ? "+" : l[0] === "-" ? "−" : ""}</span><span>{l.slice(1) || " "}</span></div>
      ))}
    </pre>
  );
}

/* ---------- STEP090 TRUST ---------- */
function TrustView({ bundle }: Ctx) {
  const fns = bundle.result?.functions ?? [];
  const [sel, setSel] = useState(fns.find((f) => f.trust !== "TESTED")?.id ?? fns[0]?.id);
  if (!fns.length) return <div className={s.empty}>No trust labels: the job ended before translation was judged.</div>;
  const fn = fns.find((f) => f.id === sel);
  // Batch eval runs were recorded without Python coverage: every function reads unreached.
  const pyMeasured = fns.some((f) => f.python_reached);
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <div className={s.info}>
        <strong>FAILING</strong> the paragraph writes a field that differs. <strong>UNTESTED</strong> module parity is missing, the paragraph never ran, or it touches an unsupported construct.
        {" "}<strong>PARTIAL</strong> parity holds but some COBOL statements never executed or a mutant survived. <strong>TESTED</strong> parity, every statement executed, every mutant killed.
      </div>
      <div className={s.tableWrap}>
        <table className={s.table}>
          <caption className={s.srOnly}>Trust label per paragraph</caption>
          <thead><tr><th>paragraph</th><th>label</th><th>parity</th><th className={s.num}>COBOL coverage</th><th className={s.num}>Python branches</th><th className={s.num}>mutants killed</th><th>attribution</th><th>sensitive</th></tr></thead>
          <tbody>{fns.map((f) => (
            <tr key={f.id} className={s.clickable} aria-selected={f.id === sel} onClick={() => setSel(f.id)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(f.id)}>
              <td className={s.code}>{f.name}</td><td><TrustBadge trust={f.trust} /></td>
              <td>{f.parity === true ? "yes" : f.parity === false ? <span className={s.red}>no</span> : <span className={s.muted}>unproven</span>}</td>
              <td className={s.num}>{f.cobol_coverage ? `${f.cobol_coverage.covered}/${f.cobol_coverage.total}` : "—"}</td>
              <td className={s.num}>{pyMeasured ? pct(f.branch_coverage) : <span className={s.muted}>not measured</span>}</td>
              <td className={s.num}>{f.mutants.total ? `${f.mutants.killed}/${f.mutants.total}` : "—"}</td>
              <td>{f.attribution ? <span className={f.attribution === "direct" ? s.red : undefined}>{f.attribution}</span> : "—"}</td>
              <td>{f.sensitive ? "sign-off" : "—"}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {fn && <TrustReason fn={fn} />}
    </div>
  );
}

function TrustReason({ fn }: { fn: FunctionResult }) {
  const reasons: string[] = [];
  if (fn.parity === false) reasons.push("It writes a field that differs between COBOL and Python (direct suspect).");
  if (fn.parity === null) reasons.push("The module does not match, and this paragraph is not implicated either way: unproven.");
  if (fn.unsupported) reasons.push("It touches a construct outside the supported subset.");
  if (!fn.reached) reasons.push("The oracle never executed this paragraph under the corpus.");
  if (fn.cobol_coverage && fn.cobol_coverage.covered < fn.cobol_coverage.total) reasons.push(`${fn.cobol_coverage.total - fn.cobol_coverage.covered} COBOL statements never executed.`);
  if (fn.mutants.total && fn.mutants.killed < fn.mutants.total) reasons.push(`${fn.mutants.total - fn.mutants.killed} planted ${fn.mutants.total - fn.mutants.killed === 1 ? "bug" : "bugs"} survived the corpus.`);
  if (!fn.mutants.total) reasons.push("No mutation evidence for this paragraph.");
  if (fn.sensitive) reasons.push("It contains a sensitive hazard (rounding, truncation, sign, size error, date or file status), so a reviewer must sign off.");
  return (
    <Panel title={<>Why {fn.name} is <TrustBadge trust={fn.trust} /></>}>
      {reasons.length ? <ul style={{ margin: 0, paddingLeft: 20 }}>{reasons.map((r) => <li key={r}>{r}</li>)}</ul> : <p style={{ margin: 0 }}>Parity on every record, every statement executed, every mutant killed.</p>}
      {fn.cobol_coverage?.uncovered.length ? (
        <><h3 className={s.h3} style={{ marginTop: 14 }}>Statements to read by hand</h3>
          <pre className={s.codeBlock} style={{ background: "transparent" }}>{fn.cobol_coverage.uncovered.map((u) => `${String(u.line).padStart(4)}  ${u.source}`).join("\n")}</pre></>
      ) : null}
    </Panel>
  );
}

/* ---------- STEP100 EVIDENCE ---------- */
function Evidence({ bundle, packHref }: Ctx) {
  const [stage, setStage] = useState("all");
  const stages = ["all", ...new Set(bundle.ledger.map((r) => r.stage))];
  const rows = stage === "all" ? bundle.ledger : bundle.ledger.filter((r) => r.stage === stage);
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <div className={s.grid2}>
        <Panel title="Provenance">
          <table className={s.table}><tbody>{Object.entries(bundle.provenance).map(([k, v]) => <tr key={k}><td>{k.replaceAll("_", " ")}</td><td className={s.code} style={{ whiteSpace: "normal", wordBreak: "break-all" }}>{String(v ?? "—")}</td></tr>)}</tbody></table>
        </Panel>
        <Panel title="Settings of this run">
          <table className={s.table}><tbody>{Object.entries(bundle.config).map(([k, v]) => <tr key={k}><td>{k.replaceAll("_", " ")}</td><td className={s.code}>{String(v ?? "—")}</td></tr>)}
            <tr><td>replayed from cache</td><td className={s.code}>{String(bundle.replayed ?? false)}</td></tr></tbody></table>
          {packHref && <p style={{ marginTop: 12 }}><a className={s.btn} href={packHref}>Download evidence ZIP</a></p>}
        </Panel>
      </div>
      <div className={s.row}>
        <label className={s.field}><span>Stage</span>
          <select className={s.select} value={stage} onChange={(e) => setStage(e.target.value)}>{stages.map((x) => <option key={x}>{x}</option>)}</select>
        </label>
      </div>
      <LedgerTable rows={rows} />
    </div>
  );
}

export function LedgerTable({ rows }: { rows: LedgerRow[] }) {
  if (!rows.length) return <div className={s.empty}>No ledger events.</div>;
  const tokens = (r: LedgerRow) => {
    const i = Number(r.original_input_tokens || r.input_tokens || 0), o = Number(r.original_output_tokens || r.output_tokens || 0);
    return i || o ? `${i} / ${o}` : r.prompt_hash ? "not recorded" : "";
  };
  return (
    <div className={s.tableWrap}>
      <table className={s.table}>
        <thead><tr><th className={s.num}>seq</th><th>stage</th><th>unit</th><th>status</th><th className={s.num}>attempt</th><th>prompt hash</th><th className={s.num}>tokens in / out</th><th className={s.num}>ms</th><th>error</th></tr></thead>
        <tbody>{rows.map((r) => (
          <tr key={r.seq}>
            <td className={s.num}>{r.seq}</td><td className={s.code}>{r.stage}</td><td className={s.code}>{String(r.unit ?? "")}</td>
            <td className={r.status === "failed" ? s.red : r.status === "ok" ? s.okText : undefined}>{r.status}</td>
            <td className={s.num}>{r.attempt != null ? String(r.attempt) : ""}</td>
            <td className={s.code} title={String(r.prompt_hash ?? "")}>{r.prompt_hash ? shortHash(String(r.prompt_hash)) : ""}</td>
            <td className={s.num}>{tokens(r)}</td>
            <td className={s.num}>{r.latency_ms ? Math.round(Number(r.latency_ms)) : ""}</td>
            <td className={s.red}>{r.error ? String(r.error).slice(0, 120) : ""}</td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  );
}

export type { DataItem };
