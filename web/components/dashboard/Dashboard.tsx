"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import type { Bundle, DemoIndex } from "./types";
import { STEP_ORDER, jobRC, rcWord, steps, subsetBlocked, type Step, type StepId } from "./steps";
import { DEFAULT_SETTINGS, loadIndex, loadRecorded, loadSettings, packUrl, type Settings } from "./data";
import { StepView } from "./StepViews";
import { Compare } from "./Compare";
import { Live } from "./Live";
import { RCBadge, Skeleton, cx, shortHash } from "./ui";
import Mascot from "@/components/Mascot";
import { runMoods } from "@/lib/moods";

type View = { kind: "step"; id: StepId } | { kind: "compare" } | { kind: "live" } | { kind: "legend" };
const CONFIG_NAME: Record<string, string> = { B0: "B0 one-shot", B1: "B1 one-shot + repair", twinrun: "TwinRun", "twinrun-no-repair": "TwinRun, no repair" };

function readHash(): { run?: string; view?: string } {
  if (typeof window === "undefined") return {};
  return Object.fromEntries(new URLSearchParams(window.location.hash.slice(1)));
}

export default function Dashboard() {
  const [index, setIndex] = useState<DemoIndex | null>(null);
  const [indexError, setIndexError] = useState("");
  const [module, setModule] = useState("");
  const [runKey, setRunKey] = useState("");
  const [loaded, setLoaded] = useState<{ key: string; bundle: Bundle | null; error: string } | null>(null);
  const [view, setView] = useState<View>({ kind: "step", id: "analyze" });
  const [guide, setGuide] = useState(true);
  const [navOpen, setNavOpen] = useState(false);
  const mainRef = useRef<HTMLElement>(null);
  const revealMain = () => {
    setNavOpen(false);
    requestAnimationFrame(() => mainRef.current?.focus({ preventScroll: true }));
  };
  const [live, setLive] = useState<Record<string, Bundle>>({});
  const [settings, setSettings] = useState<Settings>(() => (typeof window === "undefined" ? DEFAULT_SETTINGS : loadSettings()));

  useEffect(() => {
    let on = true;
    loadIndex().then((idx) => {
      if (!on) return;
      setIndex(idx);
      const h = readHash();
      const first = h.run && (idx.runs.some((r) => r.key === h.run) || idx.offline.some((o) => o.key === h.run)) ? h.run : `${Object.keys(idx.modules)[0]}.B0.0`;
      setModule(first.startsWith("offline.") ? idx.offline.find((o) => o.key === first)!.module : first.split(".")[0]);
      setRunKey(first);
      if (h.view === "compare" || h.view === "live" || h.view === "legend") setView({ kind: h.view });
      else if (h.view && STEP_ORDER.some((x) => x.id === h.view)) setView({ kind: "step", id: h.view as StepId });
    }).catch((e) => on && setIndexError(e instanceof Error ? e.message : String(e)));
    return () => { on = false; };
  }, []);

  useEffect(() => {
    if (!runKey || runKey.startsWith("live:")) return;
    let on = true;
    loadRecorded(runKey)
      .then((b) => on && setLoaded({ key: runKey, bundle: b, error: "" }))
      .catch((e) => on && setLoaded({ key: runKey, bundle: null, error: e instanceof Error ? e.message : String(e) }));
    return () => { on = false; };
  }, [runKey]);
  const bundle = runKey.startsWith("live:") ? live[runKey.slice(5)] ?? null : loaded?.key === runKey ? loaded.bundle : null;
  const bundleError = !runKey.startsWith("live:") && loaded?.key === runKey ? loaded.error : "";

  useEffect(() => {
    if (!runKey || runKey.startsWith("live:")) return;
    const v = view.kind === "step" ? view.id : view.kind;
    window.history.replaceState(null, "", `#run=${encodeURIComponent(runKey)}&view=${v}`);
  }, [runKey, view]);

  const list: Step[] = useMemo(() => (bundle ? steps(bundle) : []), [bundle]);
  const rc = jobRC(list);

  const openRun = useCallback((key: string) => {
    if (index) {
      const off = index.offline.find((o) => o.key === key);
      setModule(off ? off.module : key.startsWith("live:") ? module : key.split(".")[0]);
    }
    setRunKey(key);
    setView({ kind: "step", id: "diff" });
  }, [index, module]);

  const onLive = useCallback((b: Bundle, done: boolean) => {
    setLive((m) => ({ ...m, [b.id]: b }));
    setRunKey(`live:${b.id}`);
    if (done) setView({ kind: "step", id: "analyze" });
  }, []);

  const changeModule = (m: string) => { setModule(m); setRunKey(`${m}.B0.0`); };

  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [view, runKey]);

  if (indexError) return <div className={s.root}><div className={s.main}><div className={s.alert}>Could not load the recorded runs ({indexError}). Rebuild them with <code>make dashboard-data</code>.</div></div></div>;

  const stepIdx = view.kind === "step" ? STEP_ORDER.findIndex((x) => x.id === view.id) : -1;
  const go = (d: number) => { const n = STEP_ORDER[stepIdx + d]; if (n) setView({ kind: "step", id: n.id }); };
  const runsForModule = index?.runs.filter((r) => r.module === module) ?? [];

  return (
    <div className={s.root} data-dashboard data-nav-open={navOpen}>
      <a href="#dashboard-main" className={s.skip}>Skip to run evidence</a>
      <header className={s.header}>
        <div className={s.headerGroup}>
          <label className={s.headerLabel} htmlFor="mod">Module</label>
          <select id="mod" className={s.headerSelect} value={module} onChange={(e) => changeModule(e.target.value)}>
            {index && Object.entries(index.modules).map(([k, m]) => <option key={k} value={k}>{m.title}</option>)}
          </select>
        </div>
        <div className={s.headerGroup}>
          <label className={s.headerLabel} htmlFor="run">Run</label>
          <select id="run" className={s.headerSelect} value={runKey} onChange={(e) => setRunKey(e.target.value)}>
            {Object.keys(CONFIG_NAME).filter((c) => runsForModule.some((r) => r.config === c)).map((c) => (
              <optgroup key={c} label={CONFIG_NAME[c]}>
                {runsForModule.filter((r) => r.config === c).map((r) => <option key={r.key} value={r.key}>{CONFIG_NAME[c]} · sample {r.seed}{r.status !== "ok" ? " · failed" : ""}</option>)}
              </optgroup>
            ))}
            {index && index.offline.some((o) => o.module === module) && (
              <optgroup label="Offline verify (recorded outputs)">
                {index.offline.filter((o) => o.module === module).map((o) => <option key={o.key} value={o.key}>{o.candidate} judged on {o.corpus === "seeds" ? "seed records only" : "generated corpus"}</option>)}
              </optgroup>
            )}
            {Object.keys(live).length > 0 && (
              <optgroup label="Live runs">{Object.values(live).map((b) => <option key={b.id} value={`live:${b.id}`}>{b.config.model ?? "live"} · {b.id.slice(0, 8)} · {b.status}</option>)}</optgroup>
            )}
          </select>
        </div>
        {index?.modules[module] && <p className={s.headerNote} title={index.modules[module].summary}><b>{index.modules[module].title.split(" · ")[0]}:</b> {index.modules[module].summary}</p>}
        <div className={s.headerSpacer} />
        <button type="button" className={s.headerButton} aria-pressed={guide} onClick={() => setGuide(!guide)}>Guide {guide ? "on" : "off"}</button>
        <button type="button" className={cx(s.headerButton, s.primary)} onClick={() => { setView({ kind: "live" }); revealMain(); }}>Run with your key</button>
      </header>
      {index?.modules[module] && <p className={s.moduleNote}><b>{index.modules[module].title.split(" · ")[0]}:</b> {index.modules[module].summary}</p>}

      <button type="button" className={s.mobileSteps} aria-expanded={navOpen} aria-controls="job-navigation"
        onClick={() => setNavOpen(!navOpen)}>
        {navOpen ? "Hide job steps" : "Show job steps"}
        <span>{view.kind === "step" ? STEP_ORDER.find((step) => step.id === view.id)?.name : view.kind}</span>
      </button>
      <div className={s.body}>
        <nav id="job-navigation" className={s.rail} aria-label="Job steps and views" onClick={revealMain}>
          <div className={s.railGroup}>
            <div className={s.railTitle}>Job steps</div>
            {bundle && (
              <div className={s.railJob}>
                <strong>{runKey.startsWith("live:") ? `LIVE ${bundle.id.slice(0, 8)}` : runKey.replace(/^offline\./, "VERIFY ")}</strong><br />
                {bundle.config.model ?? "recorded candidate"} · <RCBadge rc={rc} />
              </div>
            )}
            {(list.length ? list : STEP_ORDER.map((x, i) => ({ id: x.id, number: `STEP${String((i + 1) * 10).padStart(3, "0")}`, name: x.name, rc: "FLUSH" as const, summary: "" }))).map((st) => (
              <button key={st.id} type="button" className={s.railItem} aria-current={view.kind === "step" && view.id === st.id ? "page" : undefined} onClick={() => setView({ kind: "step", id: st.id })}>
                <span className={s.railNum}>{st.number}</span><span className={s.railName}>{st.name}</span><RCBadge rc={st.rc} />
                {st.summary && <span className={s.railSub}>{st.summary}</span>}
              </button>
            ))}
          </div>
          <div className={s.railGroup}>
            <div className={s.railTitle}>Across runs</div>
            <button type="button" className={cx(s.railItem, s.railPlain)} aria-current={view.kind === "compare" ? "page" : undefined} onClick={() => setView({ kind: "compare" })}><span>Compare</span></button>
            <button type="button" className={cx(s.railItem, s.railPlain)} aria-current={view.kind === "live" ? "page" : undefined} onClick={() => setView({ kind: "live" })}><span>Run with your key</span></button>
            <button type="button" className={cx(s.railItem, s.railPlain)} aria-current={view.kind === "legend" ? "page" : undefined} onClick={() => setView({ kind: "legend" })}><span>Reading the codes</span></button>
          </div>
        </nav>

        <main id="dashboard-main" className={s.main} ref={mainRef} tabIndex={-1}>
          {!index && <Skeleton lines={8} />}
          {index && view.kind === "compare" && (
            <>
              <div className={s.sectionHead}><h1 className={s.h1}>Compare</h1><span className={cx(s.verdictMascots, s.headMascots)}><Mascot character="cob" mood="thinking" size={56} decorative /><Mascot character="pie" mood="thinking" size={56} decorative /></span><span className={s.muted}>{index.modules[module]?.title}</span></div>
              <p className={s.lede} style={{ marginBottom: 18 }}>The same harness judging different translators, samples and corpora. Failed runs stay in the comparison with their reason.</p>
              <Compare index={index} module={module} live={live} onOpen={openRun} />
            </>
          )}
          {index && view.kind === "live" && (
            <>
              <div className={s.sectionHead}><h1 className={s.h1}>Run with your key</h1><span className={cx(s.verdictMascots, s.headMascots)}><Mascot character="cob" mood="happy" size={56} decorative /><Mascot character="pie" mood="happy" size={56} decorative /></span></div>
              <p className={s.lede} style={{ marginBottom: 18 }}>Pick any provider, paste a key, fetch the models it can use or type one, and run the full job on a module. The result opens in the same step view as the recorded runs.</p>
              <Live index={index} settings={settings} setSettings={setSettings} onBundle={onLive} />
            </>
          )}
          {index && view.kind === "legend" && <Legend />}
          {index && view.kind === "step" && (
            bundleError ? <div className={s.alert}>{bundleError}</div> : !bundle ? (runKey.startsWith("live:") ? <div className={s.alert}>This live run is no longer in this tab. Start it again from Run with your key, or pick a recorded run.</div> : <Skeleton lines={10} />) : (
              <>
                <JobCard bundle={bundle} runKey={runKey} rc={rc} />
                <div className={s.section}>
                  <div className={s.sectionHead}>
                    <span className={s.stepNo}>{list[stepIdx]?.number}</span>
                    <h1 className={s.h1}>{STEP_ORDER[stepIdx].name.charAt(0) + STEP_ORDER[stepIdx].name.slice(1).toLowerCase()}</h1>
                    {list[stepIdx] && <RCBadge rc={list[stepIdx].rc} word />}
                    <span className={s.headerSpacer} />
                    <button type="button" className={s.btn} onClick={() => go(-1)} disabled={stepIdx <= 0}>Previous step</button>
                    <button type="button" className={cx(s.btn, s.btnPrimary)} onClick={() => go(1)} disabled={stepIdx >= STEP_ORDER.length - 1}>Next step</button>
                  </div>
                  <p className={s.lede}>{STEP_ORDER[stepIdx].what}</p>
                  {guide && <Guide bundle={bundle} step={STEP_ORDER[stepIdx].id} />}
                </div>
                <div className={s.section}>
                  <StepView step={STEP_ORDER[stepIdx].id} ctx={{ bundle, index, runKey: runKey.startsWith("live:") ? null : runKey, live: runKey.startsWith("live:"), packHref: runKey.startsWith("live:") ? packUrl(settings, bundle.id) : undefined }} />
                </div>
              </>
            )
          )}
        </main>
      </div>
    </div>
  );
}

function JobCard({ bundle, runKey, rc }: { bundle: Bundle; runKey: string; rc: ReturnType<typeof jobRC> }) {
  const l = bundle.label;
  const res = bundle.result;
  const config = l.config ? CONFIG_NAME[l.config] ?? l.config : l.candidate ? `verify ${l.candidate}` : "live";
  const unsupported = bundle.analysis?.unsupported ?? [];
  const constructs = [...new Set(unsupported.map((u) => u.construct))];
  const verdict = bundle.status === "failed"
    ? subsetBlocked(bundle)
      ? `Failed closed at ANALYZE: ${unsupported.length} constructs outside the supported subset (${constructs.slice(0, 4).join(", ")}${constructs.length > 4 ? ", …" : ""}). Nothing was translated.`
      : `Job ended at ${bundle.stage.toUpperCase()}: ${bundle.error ?? "failed"}`
    : res ? `${res.matched}/${res.total} output records identical${res.splits?.holdout ? `, held out ${res.splits.holdout.matched}/${res.splits.holdout.total}` : ""}. ${res.claim}` : `Status ${bundle.status}, at ${bundle.stage}.`;
  const moods = runMoods({ hasSource: true, started: bundle.status === "running" || bundle.status === "queued", status: bundle.status, error: bundle.error ?? undefined, matched: res?.matched, total: res?.total });
  return (
    <section className={s.jobCard} aria-label="Job card">
      {([
        ["job", runKey.startsWith("live:") ? bundle.id.slice(0, 12) : runKey],
        ["configuration", config + (l.seed != null ? ` · sample ${l.seed}` : "")],
        ["model", bundle.config.model ?? "recorded candidate"],
        ["corpus sha256", shortHash(bundle.provenance.corpus_sha256)],
        ["COBOL coverage", res?.cobol_coverage ? `${res.cobol_coverage.covered}/${res.cobol_coverage.total} statements` : "—"],
      ] as [string, string][]).map(([k, v]) => <div key={k} className={s.jobCell}><div className={s.jobKey}>{k}</div><div className={s.jobVal} title={v}>{v}</div></div>)}
      <div className={s.jobVerdict}><span className={s.verdictMascots}><Mascot character="cob" mood={moods.cob} size={72} decorative />{moods.pie && <Mascot character="pie" mood={moods.pie} size={72} decorative />}</span><RCBadge rc={rc} word /><p>{verdict.length > 260 ? verdict.slice(0, 258) + "…" : verdict}</p></div>
    </section>
  );
}

function Guide({ bundle, step }: { bundle: Bundle; step: StepId }) {
  const a = bundle.analysis, res = bundle.result;
  const lines: string[] = [];
  const train = bundle.diff.train, hold = bundle.diff.holdout;
  const firstDiff = train && Object.values(train.outputs).flatMap((o) => o.differences)[0];
  switch (step) {
    case "analyze":
      if (a?.unsupported.length) lines.push(`This program uses ${a.unsupported.length} constructs outside TwinRun's translation subset (${[...new Set(a.unsupported.map((u) => u.construct))].slice(0, 4).join(", ")}). ${subsetBlocked(bundle) ? "TwinRun refused translation instead of guessing." : "This run can still verify a candidate against the original COBOL; these warnings are not an execution failure."}`);
      if (a) lines.push(`Open the PERFORM graph: ${a.paragraphs.length} paragraphs with source and execution evidence. Click a node to read its COBOL.`);
      if (a?.hazards.length) lines.push(`${a.hazards.length} hazard sites were flagged. The Hazards tab shows each one and, on M1, which of the planted sites were found.`);
      break;
    case "corpus":
      lines.push("Point at the highlighted rows: those are the only records a person wrote. Everything below them came from the layout generator, which is what catches boundary bugs.");
      lines.push("Switch to Held out: these records are never shown to the repair loop.");
      break;
    case "oracle":
      if (res?.cobol_coverage) lines.push(`${res.cobol_coverage.covered} of ${res.cobol_coverage.total} COBOL statements ran. Open the listing to see execution counts per line, measured on the original program, not on the Python.`);
      break;
    case "translate":
      lines.push(`Pick a paragraph to see COBOL and Python side by side. The model is ${bundle.config.model ?? "a recorded candidate"}; its output is a proposal until the oracle agrees.`);
      break;
    case "diff":
      lines.push(train ? (train.parity ? `All ${train.total} records match byte for byte.` : `${train.total - train.matched} of ${train.total} records differ.`) : "Execution did not run.");
      if (firstDiff?.fields?.[0]) lines.push(`First difference: record ${firstDiff.record}, field ${firstDiff.fields[0].field}: COBOL wrote ${firstDiff.fields[0].expected}, Python wrote ${firstDiff.fields[0].actual}. Click a row to see the whole record split by its layout.`);
      break;
    case "holdout":
      lines.push(hold ? `${hold.matched}/${hold.total} held-out records match. These never reached a repair prompt, so matching them is stronger evidence than the training records, but still parity on tested inputs.` : "No held-out split in this run.");
      break;
    case "repair":
      lines.push(bundle.ledger.some((r) => r.stage === "repair") ? "On a B1 run, the diff shows exactly what the repair loop changed relative to the one-shot translation from the same model sample." : "Repair did not run for this job. Compare a B0 and a B1 run of the same sample to see it.");
      break;
    case "mutate":
      if (bundle.mutation?.total) lines.push(`${bundle.mutation.killed} of ${bundle.mutation.total} planted bugs were caught. Click a survivor: its change went unnoticed by every record in the corpus.`);
      else lines.push("Mutation testing ran only for TwinRun configurations in the recorded evaluation.");
      break;
    case "trust":
      if (res?.functions.length) {
        const c = (t: string) => res.functions.filter((f) => f.trust === t).length;
        lines.push(`TESTED ${c("TESTED")}, PARTIAL ${c("PARTIAL")}, UNTESTED ${c("UNTESTED")}, FAILING ${c("FAILING")}. Click a row: the panel lists exactly which evidence is missing.`);
      }
      break;
    case "evidence":
      lines.push(`${bundle.ledger.length} ledger events, each with its prompt hash. Responses are cached by hash, which is why every recorded run here replays offline at no cost.`);
      break;
  }
  if (!lines.length) return null;
  return (
    <div className={s.guide} role="note">
      <div className={s.guideBar}><span className={s.guideTitle}>Guide</span></div>
      {lines.length === 1 ? <p>{lines[0]}</p> : <ul>{lines.map((l) => <li key={l}>{l}</li>)}</ul>}
    </div>
  );
}

function Legend() {
  const rows: [0 | 4 | 8 | 12 | "FLUSH", string][] = [
    [0, "The step's evidence is clean: outputs identical, statements executed, mutants killed."],
    [4, "Needs review: parity holds, but some statements never ran, a mutant survived, or repair changed the program."],
    [8, "Disagreement: COBOL and Python wrote different records, or a paragraph is FAILING."],
    [12, "Failed closed or failed: unsupported constructs, a rejected translation, or a sandbox failure. No verdict is claimed."],
    ["FLUSH", "The step did not run, because an earlier step ended the job or the configuration turns it off."],
  ];
  return (
    <>
      <div className={s.sectionHead}><h1 className={s.h1}>Reading the codes</h1><span className={cx(s.verdictMascots, s.headMascots)}><Mascot character="cob" mood="thinking" size={56} decorative /><Mascot character="pie" mood="happy" size={56} decorative /></span></div>
      <p className={s.lede}>Each run is read like a mainframe batch job: every step ends with a condition code, and the job&apos;s code is the worst of its steps.</p>
      <div className={s.tableWrap} style={{ marginTop: 18, maxHeight: "none" }}>
        <table className={s.table}><thead><tr><th>code</th><th>meaning</th></tr></thead>
          <tbody>{rows.map(([c, t]) => <tr key={String(c)}><td><RCBadge rc={c} word /></td><td>{t}</td></tr>)}</tbody></table>
      </div>
      <p className={s.note}>Every verdict is parity on the tested inputs. It is not a proof of equivalence, and the dashboard never says otherwise. Job codes for comparisons use {rcWord(4)} when parity holds but paragraphs still need a reviewer.</p>
    </>
  );
}
