import { useMemo, useSyncExternalStore } from "react";
import { MOCK } from "@/lib/mock";

export type Source = { name: string; text: string; sample: boolean };
export type HazardClass = "ROUNDED" | "TRUNC" | "SIZE_ERROR" | "PACKED" | "SIGN" | "DATE" | "REDEFINES" | "FILE_STATUS" | "STRING";
export interface Hazard { cls: HazardClass; line: number; reason: string }
export interface Para { name: string; start: number; end: number; hazards: Hazard[] }
export interface Analysis { paragraphs: Para[]; dataHazards: Hazard[]; unsupported: { verb: string; line: number }[]; lines: number }

const KEY = "twinrun.source.v1";
export const MAX_BYTES = 1_000_000;

/** A small, well-formed program built from the mock paragraphs. */
export const SAMPLE_SOURCE: Source = {
  name: MOCK.program.name,
  sample: true,
  text: [
    "       IDENTIFICATION DIVISION.",
    "       PROGRAM-ID. PAYROLL-CALC.",
    "       DATA DIVISION.",
    "       WORKING-STORAGE SECTION.",
    "       01 EMP-REC.",
    "          05 EMP-ID     PIC 9(6).",
    "          05 EMP-RATE   PIC 9(3)V99.",
    "          05 EMP-HOURS  PIC 9(3)V9.",
    "       01 WS-GROSS      PIC S9(7)V99.",
    "       01 WS-TAX        PIC S9(7)V99.",
    "       01 WS-NET        PIC S9(7)V99.",
    "       PROCEDURE DIVISION.",
    ...MOCK.paragraphs.flatMap((p) =>
      p.cobol.split("\n").map((l) => (/^[A-Z0-9-]+\.$/.test(l) ? `       ${l}` : `           ${l.trimStart().startsWith("(") ? "    " : ""}${l.trimStart()}`)),
    ),
  ].join("\n"),
};

export function saveSource(s: Source) { sessionStorage.setItem(KEY, JSON.stringify(s)); }
export function clearSource() { sessionStorage.removeItem(KEY); }

const RULES: { cls: HazardClass; re: RegExp; reason: string; data?: boolean }[] = [
  { cls: "ROUNDED", re: /\bROUNDED\b/, reason: "Rounding rule differs from Python's default" },
  { cls: "SIZE_ERROR", re: /ON\s+SIZE\s+ERROR/, reason: "Overflow handling must be reproduced" },
  { cls: "PACKED", re: /COMP-3|PACKED-DECIMAL/, reason: "Packed decimal encoding and sign nibble", data: true },
  { cls: "SIGN", re: /PIC\s+S9/, reason: "Signed field: sign may be dropped or flipped", data: true },
  { cls: "REDEFINES", re: /\bREDEFINES\b/, reason: "Aliased storage", data: true },
  { cls: "FILE_STATUS", re: /FILE\s+STATUS|AT\s+END|INVALID\s+KEY/, reason: "Error-path behaviour" },
  { cls: "DATE", re: /CURRENT-DATE|\bYYYY|\bYY\b/, reason: "Date handling and two-digit years" },
  { cls: "STRING", re: /\b(STRING|UNSTRING|INSPECT)\b/, reason: "Padding and truncation" },
];
const UNSUPPORTED = /\b(ALTER|EXEC\s+SQL|EXEC\s+CICS)\b|GO\s+TO\s+.*DEPENDING/;

/** Static analysis only: no LLM, no run. Line-based, so it is a heuristic. */
export function analyze(text: string): Analysis | { error: string } {
  const lines = text.split(/\r?\n/);
  const procAt = lines.findIndex((l) => /^\s*PROCEDURE\s+DIVISION/i.test(l));
  if (procAt < 0) return { error: "No PROCEDURE DIVISION found. This does not look like a COBOL program." };
  const paragraphs: Para[] = [];
  const dataHazards: Hazard[] = [];
  const unsupported: Analysis["unsupported"] = [];
  const isComment = (l: string) => l[6] === "*" || /^\s*\*>/.test(l);
  lines.forEach((l, i) => {
    if (isComment(l)) return;
    const u = l.toUpperCase();
    const n = i + 1;
    const rules = RULES.filter((r) => r.re.test(u));
    if (i < procAt) rules.filter((r) => r.data).forEach((r) => dataHazards.push({ cls: r.cls, line: n, reason: r.reason }));
    if (UNSUPPORTED.test(u)) unsupported.push({ verb: (u.match(UNSUPPORTED)?.[0] ?? "").trim(), line: n });
  });
  for (let i = procAt + 1; i < lines.length; i++) {
    const l = lines[i];
    if (isComment(l)) continue;
    const m = l.match(/^ {0,7}([A-Za-z0-9][A-Za-z0-9-]*)\.\s*$/);
    if (m && !/^(EXIT|STOP|GOBACK|CONTINUE)$/i.test(m[1])) {
      const prev = paragraphs[paragraphs.length - 1];
      if (prev) prev.end = i;
      paragraphs.push({ name: m[1].toUpperCase(), start: i + 1, end: lines.length, hazards: [] });
    }
  }
  for (const p of paragraphs) {
    for (let n = p.start; n <= p.end; n++) {
      const u = lines[n - 1].toUpperCase();
      if (isComment(lines[n - 1])) continue;
      for (const r of RULES) if (!r.data && r.re.test(u)) p.hazards.push({ cls: r.cls, line: n, reason: r.reason });
    }
  }
  if (!paragraphs.length) return { error: "No paragraphs found in the PROCEDURE DIVISION." };
  return { paragraphs, dataHazards, unsupported, lines: lines.length };
}

const noop = () => () => {};
function raw(): string | null { try { return sessionStorage.getItem(KEY); } catch { return null; } }
/** undefined while hydrating, null when nothing stored. */
export function useSource(): Source | null | undefined {
  const r = useSyncExternalStore(noop, raw, () => undefined);
  return useMemo(() => (r === undefined ? undefined : r ? (JSON.parse(r) as Source) : null), [r]);
}
