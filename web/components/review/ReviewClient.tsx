"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { MOCK } from "@/lib/mock";
import s from "@/app/review/review.module.css";
import Code, { changedLines, mismatchLines } from "./Code";
import type { LineMark } from "./Code";
import Completion from "./Completion";
import Evidence, { TRUST_CLASS } from "./Evidence";
import TopBar from "./TopBar";
import { counts, downloadPack, runStatus, summaryText } from "./pack";
import { clearDecisions, useDecisions, writeDecisions } from "./store";
import type { Decision, DecisionKind } from "./store";

const PARAS = MOCK.paragraphs;
const DEC_CLASS: Record<DecisionKind, string> = { accepted: s.cGreen, edited: s.cBlue, rejected: s.cRed };

function Ring({ n, total }: { n: number; total: number }) {
  const r = 22, c = 2 * Math.PI * r;
  return (
    <svg className={s.ring} viewBox="0 0 56 56" aria-hidden="true">
      <circle cx="28" cy="28" r={r} className={s.ringTrack} />
      <circle cx="28" cy="28" r={r} className={s.ringFill} strokeDasharray={c} strokeDashoffset={c * (1 - n / total)} />
    </svg>
  );
}

function marksFor(lines: Set<number>, mk: LineMark, into = new Map<number, LineMark>()) {
  lines.forEach((i) => { if (!into.has(i)) into.set(i, mk); });
  return into;
}

export default function ReviewClient() {
  const decisions = useDecisions();
  const [sel, setSel] = useState(0);
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState<{ id: string; prev: Decision | undefined }[]>([]);
  const [dismissed, setDismissed] = useState(false);
  const [confirmReset, setConfirmReset] = useState(false);
  const [copied, setCopied] = useState(false);
  const [live, setLive] = useState("");

  const p = PARAS[sel];
  const dec = decisions[p.id];
  const c = counts(decisions);
  const decided = PARAS.length - c.undecided;
  const complete = c.undecided === 0;
  const python = dec?.kind === "edited" && dec.python != null ? dec.python : p.python;

  const railRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const doneHeading = useRef<HTMLHeadingElement>(null);
  const textRef = useRef<HTMLTextAreaElement>(null);
  const focusDone = useRef(false);

  const fields = useMemo(() => p.diffs.map((d) => d.field), [p]);
  const cobolMarks = useMemo(() => marksFor(mismatchLines(p.cobol, "cobol", fields), "mismatch"), [p, fields]);
  const pyMarks = useMemo(() => {
    const m = marksFor(mismatchLines(python, "python", fields), "mismatch");
    return python !== p.python ? marksFor(changedLines(python, p.python), "edited", m) : m;
  }, [python, p, fields]);

  const select = (i: number) => {
    if (i < 0 || i >= PARAS.length) return;
    setSel(i);
    setEditing(false);
    railRefs.current[i]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  };

  const decide = (kind: DecisionKind, code?: string) => {
    const prev = decisions[p.id];
    const next = { ...decisions, [p.id]: { kind, at: new Date().toISOString(), ...(code != null ? { python: code } : {}) } };
    writeDecisions(next);
    setHistory((h) => [...h, { id: p.id, prev }]);
    setEditing(false);
    setDismissed(false);
    const left = PARAS.filter((x) => !next[x.id]);
    if (!left.length) {
      focusDone.current = true;
      setLive(`${p.name} ${kind}. All ${PARAS.length} paragraphs decided.`);
      return;
    }
    const after = PARAS.findIndex((x, i) => i > sel && !next[x.id]);
    const to = after >= 0 ? after : PARAS.findIndex((x) => !next[x.id]);
    setLive(`${p.name} ${kind}. Next: ${PARAS[to].name}.`);
    select(to);
  };

  const undo = () => {
    const last = history[history.length - 1];
    if (!last) return;
    const next = { ...decisions };
    if (last.prev) next[last.id] = last.prev; else delete next[last.id];
    writeDecisions(next);
    setHistory(history.slice(0, -1));
    setDismissed(false);
    const i = PARAS.findIndex((x) => x.id === last.id);
    select(i);
    setLive(`Undid decision on ${PARAS[i].name}.`);
  };

  const startEdit = () => { setDraft(python); setEditing(true); };
  const cancelEdit = () => setEditing(false);
  const saveEdit = () => {
    if (draft === p.python) decide("accepted");
    else if (draft === python && dec?.kind === "edited") setEditing(false);
    else decide("edited", draft);
  };

  const restart = () => {
    clearDecisions();
    setHistory([]);
    setDismissed(false);
    setConfirmReset(false);
    setEditing(false);
    setSel(0);
    setLive("Review reset. All paragraphs undecided.");
    requestAnimationFrame(() => railRefs.current[0]?.focus());
  };

  const exportPack = () => {
    downloadPack(decisions);
    setLive(c.undecided ? `Evidence pack downloaded. ${c.undecided} paragraphs marked undecided.` : "Evidence pack downloaded.");
  };

  const copySummary = async () => {
    try {
      await navigator.clipboard.writeText(summaryText(decisions));
      setCopied(true);
      setLive("Summary copied to clipboard.");
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setLive("Copy failed. Use Download evidence pack instead.");
    }
  };

  useEffect(() => {
    const t = textRef.current;
    if (editing && t) { t.focus(); t.setSelectionRange(t.value.length, t.value.length); }
  }, [editing]);

  useEffect(() => {
    if (complete && !dismissed && focusDone.current) {
      focusDone.current = false;
      doneHeading.current?.focus();
      doneHeading.current?.scrollIntoView({ block: "center" });
    }
  }, [complete, dismissed]);

  useEffect(() => {
    if (!confirmReset) return;
    const t = setTimeout(() => setConfirmReset(false), 4000);
    return () => clearTimeout(t);
  }, [confirmReset]);

  const keys = useRef({ select, decide, undo, startEdit, sel, editing });
  useEffect(() => { keys.current = { select, decide, undo, startEdit, sel, editing }; });
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      if (e.repeat || e.ctrlKey || e.metaKey || e.altKey) return;
      if (t && (t.tagName === "TEXTAREA" || t.tagName === "INPUT" || t.isContentEditable)) return;
      const k = keys.current;
      if (k.editing) return;
      const key = e.key.toLowerCase();
      if (key === "j") k.select(k.sel + 1);
      else if (key === "k") k.select(k.sel - 1);
      else if (key === "a") k.decide("accepted");
      else if (key === "r") k.decide("rejected");
      else if (key === "u") k.undo();
      else if (key === "e") { e.preventDefault(); k.startEdit(); }
      else return;
      if (document.activeElement && railRefs.current.includes(document.activeElement as HTMLButtonElement))
        requestAnimationFrame(() => railRefs.current[keys.current.sel]?.focus());
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  const bad = runStatus(p) === "mismatch";

  return (
    <div className={s.page}>
      <a className={s.skip} href="#workspace">Skip to review</a>
      <TopBar complete={complete} onExport={exportPack} />

      <div className={s.shell}>
        <aside className={s.rail} aria-label="Paragraphs">
          <div className={s.railHead}>
            <div className={s.ringWrap}>
              <Ring n={decided} total={PARAS.length} />
              <span className={s.ringNum}><span>{decided}<small>/{PARAS.length}</small></span></span>
            </div>
            <div>
              <p className={s.railTitle}>{MOCK.program.name}</p>
              <p className={s.railSub} aria-live="polite">{decided} of {PARAS.length} decided</p>
            </div>
          </div>

          <ol className={s.plist}>
            {PARAS.map((x, i) => {
              const d = decisions[x.id];
              const rs = runStatus(x);
              return (
                <li key={x.id}>
                  <button
                    type="button" className={s.pitem} aria-current={i === sel ? "true" : undefined}
                    ref={(el) => { railRefs.current[i] = el; }} onClick={() => select(i)}
                  >
                    <span className={`${s.pdot} ${d ? DEC_CLASS[d.kind] : ""}`} aria-hidden="true">
                      {d ? (d.kind === "accepted" ? "✓" : d.kind === "edited" ? "✎" : "✕") : i + 1}
                    </span>
                    <span className={s.pmain}>
                      <span className={s.pname}>{x.name}</span>
                      <span className={s.pchips}>
                        <span className={`${s.chip} ${rs === "mismatch" ? s.cRed : s.cNeutral}`}>{rs === "mismatch" ? `${x.records.mismatched} mismatch` : "match"}</span>
                        <span className={`${s.chip} ${TRUST_CLASS[x.trust]}`}>trust {x.trust}</span>
                      </span>
                    </span>
                    <span className={s.srOnly}>, {d ? d.kind : "undecided"}</span>
                  </button>
                </li>
              );
            })}
          </ol>

          <div className={s.railFoot}>
            <p className={s.railMeta}>{MOCK.program.records.toLocaleString("en-US")} records, {MOCK.program.runs} runs, {MOCK.program.model}</p>
            <button
              type="button" className={s.resetBtn} disabled={decided === 0 && !confirmReset}
              onClick={() => (confirmReset ? restart() : setConfirmReset(true))}
            >
              {confirmReset ? "Click again to clear all decisions" : "Reset decisions"}
            </button>
          </div>
        </aside>

        <main className={s.main} id="workspace" tabIndex={-1}>
          {complete && !dismissed && (
            <Completion
              c={c} headingRef={doneHeading} copied={copied}
              onDownload={exportPack} onCopy={copySummary} onRestart={restart}
              onDismiss={() => { setDismissed(true); setLive("Summary hidden. Decisions kept."); }}
            />
          )}
          {complete && dismissed && (
            <div className={s.doneMini}>
              <span>All {PARAS.length} paragraphs decided.</span>
              <button type="button" className={s.linkBtn} onClick={() => setDismissed(false)}>Show summary</button>
            </div>
          )}

          <div key={p.id} className={s.swap}>
            <div className={s.head}>
              <div>
                <p className={s.kicker}>Paragraph {sel + 1} of {PARAS.length}</p>
                <h1 className={s.title}>{p.name}</h1>
              </div>
              <div className={s.headChips}>
                <span className={`${s.chip} ${bad ? s.cRed : s.cGreen}`}>{bad ? `${p.records.mismatched} records differ` : "parity on tested inputs"}</span>
                <span className={`${s.chip} ${TRUST_CLASS[p.trust]}`}>trust {p.trust}</span>
                <span className={`${s.chip} ${dec ? DEC_CLASS[dec.kind] : s.cNeutral}`}>{dec ? dec.kind : "undecided"}</span>
              </div>
            </div>

            <div className={s.panes}>
              <div className={s.pane}>
                <div className={s.paneHead}>
                  <span className={s.langTag} data-lang="cobol">CBL</span>
                  <h2>COBOL <small>original, run by GnuCOBOL {MOCK.program.gnucobol}</small></h2>
                </div>
                <Code src={p.cobol} lang="cobol" marks={cobolMarks} label={`COBOL source for ${p.name}`} />
              </div>
              <div className={s.pane}>
                <div className={s.paneHead}>
                  <span className={s.langTag} data-lang="python">PY</span>
                  <h2>Python <small>{dec?.kind === "edited" ? "edited by you, not re-run" : "translated by Gemini"}</small></h2>
                </div>
                {editing ? (
                  <div className={s.editor}>
                    <textarea
                      ref={textRef} value={draft} spellCheck={false} wrap="off" aria-label={`Edit Python for ${p.name}`}
                      rows={Math.max(6, draft.split("\n").length + 1)}
                      onChange={(e) => setDraft(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Escape") { e.preventDefault(); cancelEdit(); }
                        else if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); saveEdit(); }
                      }}
                    />
                  </div>
                ) : (
                  <Code src={python} lang="python" marks={pyMarks} label={`Python translation for ${p.name}`} />
                )}
              </div>
            </div>
            {(cobolMarks.size > 0 || pyMarks.size > 0) && !editing && (
              <p className={s.marksLegend}>
                {cobolMarks.size > 0 && <span><i className={s.swBad} aria-hidden="true" />Lines that write the mismatched field</span>}
                {[...pyMarks.values()].includes("edited") && <span><i className={s.swEdit} aria-hidden="true" />Lines you changed</span>}
              </p>
            )}

            <Evidence p={p} dec={dec} />
          </div>
        </main>
      </div>

      <div className={s.actionBar} role="toolbar" aria-label="Review actions">
        <div className={s.actionInner}>
          {editing ? (
            <>
              <span className={s.actionInfo}><b>Editing {p.name}</b><span className={s.hideSm}> Saving records an edited decision. Evidence will need a re-run.</span></span>
              <div className={s.actionBtns}>
                <button type="button" className={`btn sm ghost ${s.abtn}`} onClick={cancelEdit}>Cancel <kbd>Esc</kbd></button>
                <button type="button" className={`btn sm ${s.abtn}`} onClick={saveEdit}>Save <kbd>Ctrl+Enter</kbd></button>
              </div>
            </>
          ) : (
            <>
              <span className={s.actionInfo}>
                <span className={s.navBtns}>
                  <button type="button" className={s.iconBtn} onClick={() => select(sel - 1)} disabled={sel === 0} aria-label="Previous paragraph" aria-keyshortcuts="k">
                    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M12 5l-5 5 5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </button>
                  <button type="button" className={s.iconBtn} onClick={() => select(sel + 1)} disabled={sel === PARAS.length - 1} aria-label="Next paragraph" aria-keyshortcuts="j">
                    <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M8 5l5 5-5 5" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" /></svg>
                  </button>
                </span>
                <b className={s.hideSm}>{p.name}</b>
                <button type="button" className={s.undoBtn} onClick={undo} disabled={!history.length} aria-keyshortcuts="u">
                  Undo <kbd>U</kbd>
                </button>
              </span>
              <div className={s.actionBtns}>
                <button type="button" className={`btn sm danger ${s.abtn} ${s.reject}`} onClick={() => decide("rejected")} aria-keyshortcuts="r" aria-pressed={dec?.kind === "rejected"}>
                  Reject <kbd>R</kbd>
                </button>
                <button type="button" className={`btn sm ghost ${s.abtn}`} onClick={startEdit} aria-keyshortcuts="e">
                  Edit <kbd>E</kbd>
                </button>
                <button type="button" className={`btn sm ${s.abtn} ${s.accept}`} onClick={() => decide("accepted")} aria-keyshortcuts="a" aria-pressed={dec?.kind === "accepted"}>
                  Accept <kbd>A</kbd>
                </button>
              </div>
            </>
          )}
        </div>
      </div>
      <div className={s.srOnly} aria-live="polite">{live}</div>
    </div>
  );
}
