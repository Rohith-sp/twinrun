"use client";

import { useMemo, useState } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import type { Bundle, DataItem, Hazard } from "./types";
import { Code, Panel, Tabs, TrustBadge, cx } from "./ui";

type Planted = { id: string; class: string; line_start: number; line_end: number; paragraph: string; reason: string };

/** The module's structure: control flow, paragraphs, record layouts and hazards. */
export function ModuleMap({ bundle, planted }: { bundle: Bundle; planted: Planted[] }) {
  const a = bundle.analysis!;
  const [view, setView] = useState<"flow" | "data" | "hazards" | "source">("flow");
  const [sel, setSel] = useState(a.paragraphs[0]?.name ?? "");
  const fns = bundle.result?.functions ?? [];
  const para = a.paragraphs.find((p) => p.name === sel);
  const fn = fns.find((f) => f.name === sel);
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <Tabs label="Module map" panelId="module-map-panel" value={view} onChange={setView} options={[["flow", "Control flow"], ["data", "Record layouts"], ["hazards", `Hazards · ${a.hazards.length}`], ["source", "Expanded source"]]} />
      <div id="module-map-panel" role="tabpanel" aria-labelledby={`module-map-panel-tab-${view}`} tabIndex={0} className={s.tabPanel}>
      {view === "flow" && (
        <div className={s.grid2}>
          <Panel title="PERFORM graph" extra={<span className={s.muted}>solid: PERFORM · dashed: falls through</span>}>
            <CallGraph bundle={bundle} selected={sel} onSelect={setSel} />
          </Panel>
          <Panel title={para ? `${para.name} · lines ${para.start}–${para.end}` : "Pick a paragraph"} extra={fn && <TrustBadge trust={fn.trust} />} flush>
            {para && <Code text={para.source} first={para.start} maxHeight={420} />}
          </Panel>
        </div>
      )}
      {view === "flow" && (
        <div className={s.tableWrap}>
          <table className={s.table}>
            <thead><tr><th>paragraph</th><th className={s.num}>lines</th><th>performs</th><th>performed by</th><th className={s.num}>hazards</th><th>label</th></tr></thead>
            <tbody>{a.paragraphs.map((p) => {
              const f = fns.find((x) => x.name === p.name);
              const hz = a.hazards.filter((h) => h.paragraph === p.name || (h.line >= p.start && h.line <= p.end)).length;
              return (
                <tr key={p.name} className={s.clickable} aria-selected={p.name === sel} onClick={() => setSel(p.name)} tabIndex={0} onKeyDown={(e) => e.key === "Enter" && setSel(p.name)}>
                  <td className={s.code}>{p.name}</td><td className={s.num}>{p.start}–{p.end}</td>
                  <td className={s.code}>{[...new Set(a.calls.filter((c) => c.from === p.name).map((c) => c.to))].join(", ") || "—"}</td>
                  <td className={s.code}>{[...new Set(a.calls.filter((c) => c.to === p.name).map((c) => c.from))].join(", ") || "—"}</td>
                  <td className={s.num}>{hz}</td><td>{f ? <TrustBadge trust={f.trust} /> : "—"}</td>
                </tr>
              );
            })}</tbody>
          </table>
        </div>
      )}
      {view === "data" && <Layouts bundle={bundle} />}
      {view === "hazards" && <Hazards hazards={a.hazards} planted={planted} sourceMap={a.source_map} />}
      {view === "source" && <Panel title="Source after COPY expansion" flush><Code text={a.expanded_source} maxHeight={640} /></Panel>}
      </div>
    </div>
  );
}

function CallGraph({ bundle, selected, onSelect }: { bundle: Bundle; selected: string; onSelect: (n: string) => void }) {
  const a = bundle.analysis!;
  const layout = useMemo(() => {
    const names = a.paragraphs.map((p) => p.name);
    const depth: Record<string, number> = {};
    const root = names[0];
    if (root) depth[root] = 0;
    const queue = root ? [root] : [];
    while (queue.length) {
      const n = queue.shift()!;
      for (const c of a.calls.filter((e) => e.from === n)) if (depth[c.to] === undefined) { depth[c.to] = depth[n] + 1; queue.push(c.to); }
    }
    names.forEach((n) => { if (depth[n] === undefined) depth[n] = 1; });
    const cols: Record<number, string[]> = {};
    names.forEach((n) => (cols[depth[n]] ??= []).push(n));
    const W = 190, H = 34, gapX = 56, gapY = 18;
    const pos: Record<string, { x: number; y: number }> = {};
    Object.entries(cols).forEach(([d, list]) => list.forEach((n, i) => { pos[n] = { x: 8 + Number(d) * (W + gapX), y: 8 + i * (H + gapY) }; }));
    const width = 16 + (Math.max(...Object.keys(cols).map(Number)) + 1) * (W + gapX) - gapX;
    const height = 16 + Math.max(...Object.values(cols).map((l) => l.length)) * (H + gapY) - gapY;
    return { pos, W, H, width, height };
  }, [a]);
  const fns = bundle.result?.functions ?? [];
  const tone = (n: string) => {
    const t = fns.find((f) => f.name === n)?.trust;
    return t === "FAILING" ? "var(--red)" : t === "PARTIAL" ? "var(--amber)" : t === "TESTED" ? "var(--ok)" : "var(--ink-3)";
  };
  const { pos, W, H } = layout;
  const edge = (from: string, to: string, dashed: boolean, i: number) => {
    const p = pos[from], q = pos[to];
    if (!p || !q) return null;
    const x1 = p.x + W, y1 = p.y + H / 2, x2 = q.x, y2 = q.y + H / 2;
    const back = x2 <= p.x;
    const d = back ? `M${p.x + W / 2},${p.y + H} C${p.x + W / 2},${p.y + H + 30} ${q.x + W / 2},${q.y + H + 30} ${q.x + W / 2},${q.y + H}`
      : `M${x1},${y1} C${x1 + 30},${y1} ${x2 - 30},${y2} ${x2},${y2}`;
    return <path key={`${from}-${to}-${i}`} d={d} fill="none" stroke={dashed ? "var(--rule-strong)" : "var(--ink-2)"} strokeWidth={1.4} strokeDasharray={dashed ? "4 4" : undefined} markerEnd="url(#arrow)" />;
  };
  return (
    <svg className={s.graph} viewBox={`0 0 ${layout.width} ${layout.height + 30}`} role="img" aria-label="Paragraph call graph">
      <defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="var(--ink-2)" /></marker></defs>
      {a.fallthrough.map((e, i) => edge(e.from, e.to, true, i))}
      {a.calls.map((e, i) => edge(e.from, e.to, false, i))}
      {Object.entries(pos).map(([n, p]) => (
        <g key={n} className={cx(s.graphNode, n === selected && s.sel)} transform={`translate(${p.x},${p.y})`} onClick={() => onSelect(n)}
          role="button" tabIndex={0} aria-label={`Paragraph ${n}`} onKeyDown={(e) => e.key === "Enter" && onSelect(n)}>
          <rect width={W} height={H} rx={2} />
          <rect width={5} height={H} fill={tone(n)} stroke="none" />
          <text x={14} y={H / 2 + 4}>{n.length > 22 ? n.slice(0, 21) + "…" : n}</text>
        </g>
      ))}
    </svg>
  );
}

function Layouts({ bundle }: { bundle: Bundle }) {
  const a = bundle.analysis!;
  const records = a.data_tree.filter((d) => d.level === 1);
  const [sel, setSel] = useState(records[0]?.name ?? "");
  const rec = records.find((r) => r.name === sel);
  const file = a.files.find((f) => f.record === sel);
  const rows: DataItem[] = [];
  const walk = (d: DataItem, depth: number) => { rows.push({ ...d, level: depth } as DataItem); d.children?.forEach((c) => walk(c, depth + 1)); };
  if (rec) walk(rec, 0);
  const total = rec?.length ?? 0;
  const leaves = rows.filter((r) => r.pic);
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <div className={s.row}>
        <label className={s.field} style={{ minWidth: 280 }}><span>Record</span>
          <select className={s.select} value={sel} onChange={(e) => setSel(e.target.value)}>{records.map((r) => <option key={r.name} value={r.name}>{r.name} · {r.length} bytes</option>)}</select>
        </label>
        {file && <span className={s.muted}>File <code>{file.name}</code> assigned to <code>{file.assign}</code>, {file.organization.toLowerCase()}, opened {file.modes.join("/").toLowerCase()}</span>}
      </div>
      {total > 0 && (
        <Panel title="Byte map">
          <svg className={s.graph} viewBox={`0 0 1000 46`} role="img" aria-label={`${sel} byte layout`}>
            {leaves.map((f, i) => {
              const x = (f.offset - (rec?.offset ?? 0)) / total * 1000, w = Math.max(f.length / total * 1000, 1);
              return (
                <g key={f.name + i}>
                  <rect x={x} y={2} width={w} height={22} fill={i % 2 ? "var(--bar)" : "var(--paper)"} stroke="var(--rule-strong)" />
                  {w > 34 && <text x={x + 4} y={17} style={{ fontSize: 10 }}>{f.name.length * 6 > w ? f.name.slice(0, Math.floor(w / 6.5)) : f.name}</text>}
                  <text x={x + 1} y={40} style={{ fontSize: 9, fill: "var(--ink-3)" }}>{f.offset - (rec?.offset ?? 0) + 1}</text>
                </g>
              );
            })}
          </svg>
        </Panel>
      )}
      <div className={s.tableWrap}>
        <table className={s.table}>
          <thead><tr><th>field</th><th>PIC</th><th>usage</th><th className={s.num}>offset</th><th className={s.num}>bytes</th><th>signed</th><th className={s.num}>source line</th></tr></thead>
          <tbody>{rows.map((r, i) => (
            <tr key={r.name + i}>
              <td className={s.code}>{"  ".repeat(r.level)}{r.name}</td><td className={s.code}>{r.pic ?? "group"}</td><td className={s.code}>{r.usage}</td>
              <td className={s.num}>{r.offset}</td><td className={s.num}>{r.length}{r.occurs > 1 ? ` ×${r.occurs}` : ""}</td><td>{r.signed ? "yes" : ""}</td><td className={s.num}>{r.line}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}

function Hazards({ hazards, planted, sourceMap }: { hazards: Hazard[]; planted: Planted[]; sourceMap?: { file: string; line: number }[] }) {
  // Same rule as twinrun/evaluation.py: planted sites use unexpanded lines, hazards use expanded lines.
  const expanded: Record<number, number[]> = {};
  sourceMap?.forEach((o, i) => { if (o.file === "<source>") (expanded[o.line] ??= []).push(i + 1); });
  const lines = (p: Planted) => {
    const out: number[] = [];
    for (let l = p.line_start; l <= p.line_end; l++) out.push(...(sourceMap ? expanded[l] ?? [] : [l]));
    return out;
  };
  const hit = (p: Planted) => hazards.some((h) => (h.kind ?? h.class) === p.class && lines(p).includes(h.line));
  const byClass = hazards.reduce<Record<string, number>>((m, h) => ({ ...m, [h.class]: (m[h.class] ?? 0) + 1 }), {});
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <p className={s.note} style={{ margin: 0 }}>Hazards are places where COBOL semantics are easy to get wrong in Python: packed decimals, truncation on MOVE, separate signs, ROUNDED, ON SIZE ERROR, legacy dates, file status. The analyzer flags them so paragraphs that touch them need a reviewer&apos;s sign-off.</p>
      <div className={s.row}>{Object.entries(byClass).map(([k, v]) => <span key={k} className={s.rc + " " + s.rcFLUSH}>{k} {v}</span>)}</div>
      {planted.length > 0 && (
        <Panel title={`Planted hazards found: ${planted.filter(hit).length} of ${planted.length}`}>
          <div className={s.tableWrap}>
            <table className={s.table}><thead><tr><th>planted</th><th>class</th><th className={s.num}>lines</th><th>reason</th><th>found</th></tr></thead>
              <tbody>{planted.map((p) => <tr key={p.id}><td className={s.code}>{p.id}</td><td className={s.code}>{p.class}</td><td className={s.num}>{p.line_start}–{p.line_end}</td><td>{p.reason}</td><td className={hit(p) ? s.okText : s.red}>{hit(p) ? "yes" : "missed"}</td></tr>)}</tbody></table>
          </div>
        </Panel>
      )}
      <div className={s.tableWrap}>
        <table className={s.table}><thead><tr><th>id</th><th>class</th><th className={s.num}>line</th><th>paragraph</th><th>reason</th></tr></thead>
          <tbody>{hazards.map((h) => <tr key={h.id}><td className={s.code}>{h.id}</td><td className={s.code}>{h.class}</td><td className={s.num}>{h.line}</td><td className={s.code}>{h.paragraph ?? "data"}</td><td>{h.reason}</td></tr>)}</tbody></table>
      </div>
    </div>
  );
}
