"use client";

import { useEffect, useState } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import type { Bundle, DemoIndex, IndexRun } from "./types";
import { jobRC, rcWord, rowRC, steps } from "./steps";
import { Bar, Diff, Panel, RCBadge, Tabs, cx, pct } from "./ui";
import { loadRecorded } from "./data";

type Props = { index: DemoIndex; module: string; live: Record<string, Bundle>; onOpen: (key: string) => void };
type View = "matrix" | "corpus" | "program" | "runs" | "cost";

export function Compare(props: Props) {
  const [view, setView] = useState<View>("matrix");
  return (
    <div>
      <Tabs label="Comparison" value={view} onChange={setView} options={[
        ["matrix", "Configurations × samples"], ["corpus", "Seeds vs generated corpus"],
        ["program", "Translation vs translation"], ["runs", "Run vs run, step by step"], ["cost", "Calls and time"],
      ]} />
      {view === "matrix" && <Matrix {...props} />}
      {view === "corpus" && <CorpusCompare {...props} />}
      {view === "program" && <ProgramCompare {...props} />}
      {view === "runs" && <RunCompare {...props} />}
      {view === "cost" && <Cost {...props} />}
    </div>
  );
}

const CONFIG_ORDER = ["B0", "B1", "twinrun", "twinrun-no-repair"];
const CONFIG_NAME: Record<string, string> = { B0: "B0 one-shot", B1: "B1 one-shot + repair", twinrun: "TwinRun", "twinrun-no-repair": "TwinRun, no repair" };
const rowsFor = (index: DemoIndex, module: string) => index.runs.filter((r) => r.module === module);

/* Every sample in one grid. Failed runs stay in place, cancelled with their reason: nothing disappears. */
function Matrix({ index, module, onOpen }: Props) {
  const rows = rowsFor(index, module);
  const seeds = [...new Set(rows.map((r) => r.seed))].sort();
  const configs = CONFIG_ORDER.filter((c) => rows.some((r) => r.config === c));
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <p className={s.note} style={{ margin: 0 }}>These are the live-model samples exported to this dashboard, a subset of the full evaluation. The complete table, including the fixture-replay runs and every API failure, is in <code>eval/results/README.md</code>; the two can differ on a given sample. Each cell is one independent model sample judged on the same frozen corpus ({rows[0]?.total ?? "—"} records, a quarter held out). Open a cell to walk its job steps.</p>
      <div className={s.tableWrap} style={{ maxHeight: "none" }}>
        <table className={s.table}>
          <thead><tr><th>configuration</th>{seeds.map((sd) => <th key={sd}>sample {sd}</th>)}<th>full parity</th></tr></thead>
          <tbody>{configs.map((c) => {
            const cells = seeds.map((sd) => rows.find((r) => r.config === c && r.seed === sd));
            const full = cells.filter((r) => r?.status === "ok" && r.parity).length;
            return (
              <tr key={c}>
                <td><strong>{CONFIG_NAME[c] ?? c}</strong><div className={s.muted} style={{ fontSize: 13, maxWidth: 260 }}>{index.configs[c]}</div></td>
                {cells.map((r, i) => <td key={i}>{r ? <Cell r={r} onOpen={onOpen} /> : "—"}</td>)}
                <td className={s.num}><strong>{full}/{cells.length}</strong></td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
    </div>
  );
}

function Cell({ r, onOpen }: { r: IndexRun; onOpen: (k: string) => void }) {
  const rc = rowRC(r);
  return (
    <button type="button" onClick={() => onOpen(r.key)} className={s.btn} style={{ height: "auto", padding: "8px 10px", display: "grid", gap: 4, textAlign: "left", width: "100%", justifyItems: "start" }}>
      <RCBadge rc={rc} word />
      {r.status === "ok" ? (
        <>
          <span className={s.mono}>{r.matched}/{r.total} records</span>
          <span className={s.muted} style={{ fontSize: 13 }}>held out {pct(r.holdout_parity_ratio, 1)}{r.repair_attempts ? ` · ${r.repair_attempts} repair` : ""}</span>
        </>
      ) : <span className={s.red} style={{ fontSize: 13, whiteSpace: "normal" }}>{reason(r.error)}</span>}
    </button>
  );
}

function reason(error?: string | null) {
  if (!error) return "failed";
  if (error.startsWith("Unsupported COBOL")) return "failed closed: unsupported constructs";
  if (error.includes("unavailable")) return "provider unavailable (HTTP 503), not a verdict";
  return error.length > 90 ? error.slice(0, 88) + "…" : error;
}

/* The deciding evidence: the same one-shot translation, judged on 8 seed records and on the generated corpus. */
function CorpusCompare({ index, onOpen }: Props) {
  const offline = index.offline;
  const [b0, setB0] = useState<Bundle | null>(null);
  useEffect(() => { loadRecorded("offline.b0-generated").then(setB0).catch(() => setB0(null)); }, []);
  if (!offline.length) return <div className={s.empty}>No offline verify runs were exported.</div>;
  const order = ["offline.b0-seeds", "offline.b0-generated", "offline.twinrun-generated"];
  const label: Record<string, string> = {
    "offline.b0-seeds": "One-shot translation, judged on the 8 hand-written seed records",
    "offline.b0-generated": "Same translation, judged on the generated corpus",
    "offline.twinrun-generated": "TwinRun translation, judged on the generated corpus",
  };
  const firstDiffs = b0?.diff.train?.outputs ? Object.values(b0.diff.train.outputs).flatMap((o) => o.differences).slice(0, 6) : [];
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <p className={s.note} style={{ margin: 0 }}>Recorded model outputs replayed through <code>twinrun verify</code>; no API calls. The one-shot translation looks perfect on the records a person wrote, and is wrong on records the layout generator wrote.</p>
      <div className={s.tableWrap} style={{ maxHeight: "none" }}>
        <table className={s.table}>
          <thead><tr><th>candidate and corpus</th><th>verdict</th><th className={s.num}>records</th><th style={{ width: "28%" }}></th><th className={s.num}>train</th><th className={s.num}>held out</th></tr></thead>
          <tbody>{order.map((k) => offline.find((o) => o.key === k)).filter(Boolean).map((o) => {
            const rc = o!.parity ? 0 : 8;
            return (
              <tr key={o!.key} className={s.clickable} onClick={() => onOpen(o!.key)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && onOpen(o!.key)}>
                <td>{label[o!.key]}</td><td><RCBadge rc={rc} word /></td>
                <td className={s.num}>{o!.matched}/{o!.total}</td>
                <td><Bar value={o!.matched ?? 0} total={o!.total ?? 0} tone={rc ? "bad" : undefined} /></td>
                <td className={s.num}>{o!.splits?.train ? `${o!.splits.train.matched}/${o!.splits.train.total}` : "—"}</td>
                <td className={s.num}>{o!.splits?.holdout ? `${o!.splits.holdout.matched}/${o!.splits.holdout.total}` : "not split"}</td>
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      {firstDiffs.length > 0 && (
        <Panel title="What the seed records could not catch">
          <div className={s.tableWrap}>
            <table className={s.table}><thead><tr><th className={s.num}>record</th><th>field</th><th>COBOL</th><th>one-shot Python</th></tr></thead>
              <tbody>{firstDiffs.flatMap((d) => (d.fields ?? []).map((f, i) => (
                <tr key={`${d.record}-${i}`}><td className={s.num}>{d.record}</td><td className={s.code}>{f.field}</td><td className={s.code}>{f.expected}</td><td className={cx(s.code, s.red)}>{f.actual}</td></tr>
              )))}</tbody></table>
          </div>
          <p className={s.note}>Negative zero and an overflowing PIC 9(8) date: boundary values a person rarely types, and exactly what the layout generator produces.</p>
        </Panel>
      )}
    </div>
  );
}

function useRunOptions(index: DemoIndex, module: string, live: Record<string, Bundle>) {
  const recorded = rowsFor(index, module).filter((r) => r.status === "ok").map((r) => [r.key, `${CONFIG_NAME[r.config] ?? r.config} · sample ${r.seed}`] as [string, string]);
  const offline = index.offline.filter((o) => o.module === module).map((o) => [o.key, `verify: ${o.candidate} on ${o.corpus}`] as [string, string]);
  const liveOpts = Object.entries(live).map(([id, b]) => [`live:${id}`, `live: ${b.config.model ?? id.slice(0, 8)}`] as [string, string]);
  return [...recorded, ...offline, ...liveOpts];
}

function useBundle(key: string, live: Record<string, Bundle>) {
  const [loaded, setLoaded] = useState<{ key: string; bundle: Bundle | null } | null>(null);
  useEffect(() => {
    let on = true;
    if (key && !key.startsWith("live:")) loadRecorded(key).then((x) => on && setLoaded({ key, bundle: x })).catch(() => on && setLoaded({ key, bundle: null }));
    return () => { on = false; };
  }, [key]);
  if (key.startsWith("live:")) return live[key.slice(5)] ?? null;
  return loaded?.key === key ? loaded.bundle : null;
}

function Picker({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (v: string) => void }) {
  return (
    <label className={s.field} style={{ minWidth: 280, flex: 1 }}><span>{label}</span>
      <select className={s.select} value={value} onChange={(e) => onChange(e.target.value)}>{options.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
    </label>
  );
}

function ProgramCompare({ index, module, live }: Props) {
  const options = useRunOptions(index, module, live);
  const has = (k: string) => options.some(([o]) => o === k);
  const [a, setA] = useState(has(`${module}.B0.0`) ? `${module}.B0.0` : options[0]?.[0] ?? "");
  const [b, setB] = useState(has(`${module}.B1.0`) ? `${module}.B1.0` : options[1]?.[0] ?? "");
  const A = useBundle(a, live), B = useBundle(b, live);
  const presets: [string, string, string][] = [
    ["One-shot vs repaired", `${module}.B0.0`, `${module}.B1.0`],
    ["One-shot vs TwinRun", `${module}.B0.0`, `${module}.twinrun.0`],
    ["Two one-shot samples", `${module}.B0.0`, `${module}.B0.1`],
    ["Two TwinRun samples", `${module}.twinrun.0`, `${module}.twinrun.1`],
  ].filter(([, x, y]) => has(x) && has(y)) as [string, string, string][];
  return (
    <div style={{ display: "grid", gap: 14 }}>
      {presets.length > 0 && <div className={s.row}>{presets.map(([t, x, y]) => <button key={t} type="button" className={s.btn} aria-pressed={a === x && b === y} onClick={() => { setA(x); setB(y); }}>{t}</button>)}</div>}
      <div className={s.row}><Picker label="Left (−)" value={a} options={options} onChange={setA} /><Picker label="Right (+)" value={b} options={options} onChange={setB} /></div>
      {A && B ? (
        A.translation.program && B.translation.program
          ? <Panel title={`${A.translation.program.split("\n").length} lines vs ${B.translation.program.split("\n").length} lines`} extra={<span className={s.row}><RCBadge rc={jobRC(steps(A))} /> vs <RCBadge rc={jobRC(steps(B))} /></span>} flush><Diff left={A.translation.program} right={B.translation.program} /></Panel>
          : <div className={s.empty}>One of these runs has no accepted translation.</div>
      ) : <div className={s.info}>Loading both runs…</div>}
    </div>
  );
}

function RunCompare({ index, module, live }: Props) {
  const options = useRunOptions(index, module, live);
  const [a, setA] = useState(options.find(([k]) => k.includes(".B0."))?.[0] ?? options[0]?.[0] ?? "");
  const [b, setB] = useState(options.find(([k]) => k.includes(".twinrun.") && !k.includes("no-repair"))?.[0] ?? options[1]?.[0] ?? "");
  const A = useBundle(a, live), B = useBundle(b, live);
  const sa = A ? steps(A) : [], sb = B ? steps(B) : [];
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div className={s.row}><Picker label="Run A" value={a} options={options} onChange={setA} /><Picker label="Run B" value={b} options={options} onChange={setB} /></div>
      {A && B ? (
        <div className={s.tableWrap} style={{ maxHeight: "none" }}>
          <table className={s.table}>
            <thead><tr><th>step</th><th>run A</th><th></th><th>run B</th><th></th></tr></thead>
            <tbody>
              {sa.map((x, i) => (
                <tr key={x.id}>
                  <td className={s.code}>{x.number} {x.name}</td>
                  <td><RCBadge rc={x.rc} /></td><td>{x.summary}</td>
                  <td><RCBadge rc={sb[i]?.rc ?? "FLUSH"} /></td><td>{sb[i]?.summary}</td>
                </tr>
              ))}
              <tr><td><strong>JOB</strong></td><td><RCBadge rc={jobRC(sa)} /></td><td>{rcWord(jobRC(sa))}</td><td><RCBadge rc={jobRC(sb)} /></td><td>{rcWord(jobRC(sb))}</td></tr>
            </tbody>
          </table>
        </div>
      ) : <div className={s.info}>Loading both runs…</div>}
    </div>
  );
}

function Cost({ index, module }: Props) {
  const rows = rowsFor(index, module);
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <p className={s.note} style={{ margin: 0 }}>Model calls include retries. Token counts were not stored for responses served from the cache, so they show as not recorded rather than zero; cost needs configured prices and is not estimated here.</p>
      <div className={s.tableWrap} style={{ maxHeight: "none" }}>
        <table className={s.table}>
          <thead><tr><th>run</th><th>verdict</th><th className={s.num}>model calls</th><th className={s.num}>tokens</th><th className={s.num}>repairs</th><th className={s.num}>seconds</th><th className={s.num}>mutants killed</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.key} className={r.status !== "ok" ? s.cancelled : undefined}>
              <td className={s.code}>{CONFIG_NAME[r.config] ?? r.config} · {r.seed}</td><td><RCBadge rc={rowRC(r)} /></td>
              <td className={s.num}>{r.model_calls}</td><td className={s.num}>{r.tokens ?? "not recorded"}</td>
              <td className={s.num}>{r.repair_attempts ?? "—"}</td><td className={s.num}>{r.elapsed_seconds != null ? r.elapsed_seconds.toFixed(1) : "—"}</td>
              <td className={s.num}>{r.mutation_total ? `${r.mutation_killed}/${r.mutation_total}` : "—"}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
