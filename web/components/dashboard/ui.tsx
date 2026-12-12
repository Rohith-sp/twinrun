"use client";

import { useMemo, useRef, useState, type ReactNode } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import { rcText, rcWord, type RC } from "./steps";
import type { DataItem, Trust } from "./types";
import { hunks, lineDiff } from "./linediff";

export const cx = (...names: (string | false | null | undefined)[]) => names.filter(Boolean).join(" ");

export function RCBadge({ rc, word = false }: { rc: RC; word?: boolean }) {
  return <span className={cx(s.rc, s[`rc${rc}`])} title={rcWord(rc)}>{rcText(rc)}{word && <span>{rcWord(rc)}</span>}</span>;
}

export function TrustBadge({ trust }: { trust: Trust }) {
  return <span className={cx(s.trust, s[`trust${trust}`])}>{trust}</span>;
}

export function Panel({ title, extra, children, flush }: { title: ReactNode; extra?: ReactNode; children: ReactNode; flush?: boolean }) {
  return (
    <section className={s.panel}>
      <div className={s.panelHead}><h2 className={s.h3}>{title}</h2>{extra}</div>
      <div className={flush ? undefined : s.panelBody}>{children}</div>
    </section>
  );
}

export function Figures({ items }: { items: [string, ReactNode][] }) {
  return (
    <div className={s.figures}>
      {items.map(([k, v]) => <div key={k} className={s.figure}><div className={s.figureVal}>{v}</div><div className={s.figureKey}>{k}</div></div>)}
    </div>
  );
}

export function Bar({ value, total, tone }: { value: number; total: number; tone?: "bad" | "warn" }) {
  const pct = total ? Math.round((value / total) * 1000) / 10 : 0;
  return (
    <div className={s.bar} role="img" aria-label={`${value} of ${total}`}>
      <div className={cx(s.barFill, tone && s[tone])} style={{ width: `${pct}%` }} />
    </div>
  );
}

export function Tabs<T extends string>({ value, options, onChange, label, panelId }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string; panelId?: string }) {
  return (
    <div className={s.tabs} role="tablist" aria-label={label}>
      {options.map(([v, text]) => (
        <button key={v} role="tab" type="button" className={s.tab} aria-selected={v === value}
          id={panelId ? `${panelId}-tab-${v}` : undefined} aria-controls={panelId}
          tabIndex={v === value ? 0 : -1}
          onKeyDown={(event) => {
            const current = options.findIndex(([key]) => key === v);
            const next = event.key === "ArrowRight" ? (current + 1) % options.length
              : event.key === "ArrowLeft" ? (current + options.length - 1) % options.length
              : event.key === "Home" ? 0 : event.key === "End" ? options.length - 1 : -1;
            if (next < 0) return;
            event.preventDefault();
            onChange(options[next][0]);
            event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
          }}
          onClick={() => onChange(v)}>{text}</button>
      ))}
    </div>
  );
}

/** Source with line numbers; `marks` tints lines, `first` is the first line's number. */
export function Code({ text, first = 1, marks, maxHeight }: { text: string; first?: number; marks?: Record<number, "miss" | "mark">; maxHeight?: number }) {
  const lines = text.replace(/\n$/, "").split("\n");
  return (
    <pre className={s.codeBlock} style={maxHeight ? { maxHeight } : undefined}>
      {lines.map((line, i) => (
        <div key={i} className={cx(s.codeLine, marks?.[first + i] && s[marks[first + i]])}>
          <span>{first + i}</span><span>{line || " "}</span>
        </div>
      ))}
    </pre>
  );
}

export function Diff({ left, right, context = 3, maxHeight = 520 }: { left: string; right: string; context?: number; maxHeight?: number }) {
  const rows = useMemo(() => hunks(lineDiff(left, right), context), [left, right, context]);
  const changed = rows.filter((r) => r.kind === "add" || r.kind === "del").length;
  if (!changed) return <div className={s.empty}>The two programs are identical.</div>;
  return (
    <pre className={s.codeBlock} style={{ maxHeight }}>
      {rows.map((r, i) => r.kind === "skip"
        ? <div key={i} className={s.diffSkip}>{r.count} unchanged lines</div>
        : (
          <div key={i} className={cx(s.diffLine, r.kind === "add" && s.diffAdd, r.kind === "del" && s.diffDel)}>
            <span>{r.a ?? ""}</span><span>{r.b ?? ""}</span><span>{r.kind === "add" ? "+" : r.kind === "del" ? "−" : ""}</span><span>{r.text || " "}</span>
          </div>
        ))}
    </pre>
  );
}

/** Elementary fields of a record layout, in byte order. */
export function leaves(items: DataItem[] | undefined): DataItem[] {
  const out: DataItem[] = [];
  const walk = (list: DataItem[]) => list.forEach((d) => (d.children?.length ? walk(d.children) : d.pic ? out.push(d) : null));
  walk(items ?? []);
  return out.sort((a, b) => a.offset - b.offset);
}

/** One record split by its layout. With `actual`, the Python side sits under the oracle and differing fields turn red. */
export function RecordView({ expected, actual, layout }: { expected: string; actual?: string; layout: DataItem[] }) {
  const fields = layout.length ? layout : [{ name: "RECORD", offset: 0, length: Math.max(expected.length, actual?.length ?? 0), pic: "X" } as DataItem];
  const base = fields[0]?.offset ?? 0;
  const slice = (text: string, f: DataItem) => text.slice(f.offset - base, f.offset - base + f.length);
  const lastEnd = Math.max(...fields.map((f) => f.offset - base + f.length));
  const tail = (t?: string) => (t && t.length > lastEnd ? t.slice(lastEnd) : "");
  return (
    <div className={s.record}>
      <div className={s.recSide}><span>field</span><span>{actual !== undefined ? "COBOL" : "value"}</span>{actual !== undefined && <span>Python</span>}</div>
      {fields.map((f) => {
        const e = slice(expected, f);
        const a = actual !== undefined ? slice(actual, f) : undefined;
        const bad = a !== undefined && a !== e;
        return (
          <div key={`${f.name}-${f.offset}`} className={cx(s.recField, bad && s.recBad)} title={`${f.name} PIC ${f.pic ?? ""} · bytes ${f.offset - base + 1}–${f.offset - base + f.length}`}>
            <span className={s.recName}>{f.name}{bad ? " · differs" : ""}</span>
            <span className={s.recVal}>{e.replaceAll(" ", "·") || " "}</span>
            {a !== undefined && <span className={s.recVal}>{a.replaceAll(" ", "·") || " "}</span>}
          </div>
        );
      })}
      {(tail(expected) || tail(actual)) && (
        <div className={cx(s.recField, tail(expected) !== tail(actual) && actual !== undefined && s.recBad)}>
          <span className={s.recName}>overflow</span><span className={s.recVal}>{tail(expected) || " "}</span>
          {actual !== undefined && <span className={s.recVal}>{tail(actual) || " "}</span>}
        </div>
      )}
    </div>
  );
}

/** Long record lists keep guide words: the first and last record in view, like a lexicon's page head. */
export function RecordTable({ records, layout, highlight }: { records: string[]; layout: DataItem[]; highlight?: Set<number> }) {
  const ref = useRef<HTMLDivElement>(null);
  const [range, setRange] = useState<[number, number]>([1, Math.min(records.length, 14)]);
  const rowH = 31;
  const onScroll = () => {
    const el = ref.current;
    if (!el) return;
    const first = Math.max(1, Math.floor(el.scrollTop / rowH) + 1);
    setRange([first, Math.min(records.length, first + Math.floor(el.clientHeight / rowH) - 1)]);
  };
  const fields = leaves(layout);
  return (
    <div>
      <div className={s.guideWords} aria-live="polite"><span>record {range[0]}</span><span>{records.length} records</span><span>record {range[1]}</span></div>
      <div className={s.tableWrap} ref={ref} onScroll={onScroll} style={{ maxHeight: 440 }}>
        <table className={s.table}>
          <thead><tr><th className={s.num}>#</th>{fields.length ? fields.map((f) => <th key={f.name + f.offset} title={`PIC ${f.pic}`}>{f.name}<span className={s.muted}> {f.pic}</span></th>) : <th>record</th>}</tr></thead>
          <tbody>
            {records.map((r, i) => (
              <tr key={i} aria-selected={highlight?.has(i + 1) || undefined}>
                <td className={s.num}>{i + 1}</td>
                {fields.length
                  ? fields.map((f) => <td key={f.name + f.offset} className={s.code}>{r.slice(f.offset - fields[0].offset, f.offset - fields[0].offset + f.length).replaceAll(" ", "·")}</td>)
                  : <td className={s.code}>{r}</td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function Skeleton({ lines = 6 }: { lines?: number }) {
  return <div style={{ display: "grid", gap: 10, marginTop: 24 }} aria-busy="true" aria-label="Loading">{Array.from({ length: lines }, (_, i) => <div key={i} className={s.skeleton} style={{ width: `${90 - (i % 3) * 18}%` }} />)}</div>;
}

export const pct = (n: number | null | undefined, digits = 0) => (n == null ? "—" : `${(n * 100).toFixed(digits)}%`);
export const shortHash = (h?: string | null) => (h ? `${h.slice(0, 10)}…` : "—");
