import type { ReactNode } from "react";
import s from "@/app/review/review.module.css";

export type Lang = "cobol" | "python";
export type LineMark = "mismatch" | "edited" | undefined;

const KW: Record<Lang, Set<string>> = {
  cobol: new Set(("READ INTO AT END MOVE TO END-READ COMPUTE IF END-IF ROUNDED SUBTRACT FROM GIVING ON SIZE ERROR " +
    "END-SUBTRACT ZERO WRITE PERFORM UNTIL ELSE ADD MULTIPLY DIVIDE BY DISPLAY").split(" ")),
  python: new Set(("def return if else elif for while in is not and or None True False import from as with " +
    "lambda pass").split(" ")),
};
const BUILTIN = new Set(["round", "abs", "fixed", "D", "fmt_record", "len", "int", "str"]);

const TOKEN = /(\*>.*$|#.*$)|('[^']*'|"[^"]*")|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][\w-]*)/g;

function highlight(line: string, lang: Lang, first: boolean): ReactNode[] {
  const out: ReactNode[] = [];
  let last = 0;
  let k = 0;
  for (const m of line.matchAll(TOKEN)) {
    const i = m.index ?? 0;
    if (i > last) out.push(line.slice(last, i));
    const [tok, com, str, num, word] = m;
    let cls: string | undefined;
    if (com && (lang === "python" ? com.startsWith("#") : com.startsWith("*>"))) cls = s.tCom;
    else if (str) cls = s.tStr;
    else if (num) cls = s.tNum;
    else if (word) {
      if (KW[lang].has(word)) cls = s.tKw;
      else if (lang === "python" && BUILTIN.has(word)) cls = s.tFn;
      else if (lang === "cobol" && first && i === 0) cls = s.tFn;
      else if (lang === "python" && line.slice(0, i).trimEnd().endsWith("def")) cls = s.tFn;
    }
    out.push(cls ? <span key={k++} className={cls}>{tok}</span> : tok);
    last = i + tok.length;
  }
  if (last < line.length) out.push(line.slice(last));
  return out;
}

export function mismatchLines(src: string, lang: Lang, fields: string[]): Set<number> {
  const hit = new Set<number>();
  if (!fields.length) return hit;
  const keys = fields.map((f) =>
    lang === "cobol" ? f.toUpperCase() : f.replace(/^(WS|EMP|PS)-/i, "").toLowerCase().replace(/-/g, "_"));
  src.split("\n").forEach((line, i) => {
    const l = lang === "cobol" ? line.toUpperCase() : line;
    if (keys.some((key) => (lang === "cobol" ? l.includes(key) : new RegExp(`\\b${key}\\b`).test(l)))) hit.add(i);
  });
  return hit;
}

export function changedLines(next: string, orig: string): Set<number> {
  const before = new Set(orig.split("\n").map((l) => l.trim()));
  const hit = new Set<number>();
  next.split("\n").forEach((l, i) => { if (l.trim() && !before.has(l.trim())) hit.add(i); });
  return hit;
}

interface Props { src: string; lang: Lang; marks: Map<number, LineMark>; label: string }

export default function Code({ src, lang, marks, label }: Props) {
  const lines = src.split("\n");
  return (
    <div className={s.code} role="region" aria-label={label} tabIndex={0}>
      <pre className={s.pre}>
        {lines.map((line, i) => {
          const mk = marks.get(i);
          return (
            <span key={i} className={`${s.ln} ${mk === "mismatch" ? s.lnBad : mk === "edited" ? s.lnEdit : ""}`}>
              <span className={s.num} aria-hidden="true">{i + 1}</span>
              <span className={s.txt}>{line === "" ? " " : highlight(line, lang, i === 0)}</span>
              {mk && <span className={s.srOnly}> ({mk === "mismatch" ? "line tied to mismatched field" : "changed by reviewer"})</span>}
            </span>
          );
        })}
      </pre>
    </div>
  );
}
