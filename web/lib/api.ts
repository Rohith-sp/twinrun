export type Source = {
  name: string; text: string; sample: boolean;
  copybooks?: Record<string, string>; inputs?: Record<string, string>; publicSource?: boolean;
};
export type Decision = {
  function_id?: string; kind: "accepted" | "edited" | "rejected";
  reviewer: string; reason: string; signoff: boolean; python?: string;
};
export type RunFunction = {
  id: string; name: string; source_lines: [number, number]; cobol: string; python: string;
  trust: "TESTED" | "PARTIAL" | "UNTESTED" | "FAILING"; sensitive: boolean;
  /** COBOL statement coverage of this paragraph, measured on the oracle. */
  cobol_coverage?: { total: number; covered: number; ratio: number; reached: boolean;
    uncovered: { line: number; source_line: string; verb: string; source: string }[] } | null;
  /** "direct": writes a differing field. "upstream": feeds one. Suspects, not proof. */
  attribution?: "direct" | "upstream" | "unattributed" | null;
  records: { total: number; matched: number; mismatched: number };
  record_attribution?: string;
  branch_coverage: unknown;
  mutants: { killed: number; total: number; survivors: unknown[] };
  diffs: unknown[]; assumptions: unknown[]; explanation: string; model_id: string; prompt_hash: string;
};
export type Run = {
  id: string; status: "queued" | "running" | "completed" | "failed"; stage: string; error?: string;
  result?: { parity: unknown; matched: number; total: number; functions: RunFunction[]; replayed: boolean;
    splits?: Record<string, { parity: boolean; matched: number; total: number }>;
    cobol_coverage?: { covered: number; total: number } | null;
    attribution?: { fields: string[]; direct: string[]; upstream: string[] } };
  ledger: Record<string, unknown>[];
  decisions?: Record<string, unknown>[];
};
export type Sample = { name: string; source: string; copybooks: Record<string, string>; inputs: Record<string, string> };
export const MAX_BYTES = 1_000_000;

export function latestDecisions(rows: Record<string, unknown>[]): Record<string, Decision["kind"]> {
  const result: Record<string, Decision["kind"]> = {};
  const kinds: Record<string, Decision["kind"]> = { accept: "accepted", edit: "edited", reject: "rejected", accepted: "accepted", edited: "edited", rejected: "rejected" };
  for (const row of rows) {
    if (typeof row.function_id === "string" && typeof row.kind === "string" && Object.hasOwn(kinds, row.kind)) result[row.function_id] = kinds[row.kind];
  }
  return result;
}

export function payloadFor(source: Source) {
  if (!source.publicSource) throw new Error("Confirm that this is public source before sending it to the server.");
  if (!source.text.trim()) throw new Error("Choose a non-empty COBOL source file.");
  return { name: source.name, source: source.text, copybooks: source.copybooks ?? {}, inputs: source.inputs ?? {}, public_source: true };
}

export async function api<T>(path: string, init: RequestInit = {}, transport: typeof fetch = fetch): Promise<T> {
  let response: Response;
  // A stalled backend must not leave the UI waiting forever.
  const timeout = AbortSignal.timeout(120_000);
  const signal = init.signal ? AbortSignal.any([init.signal, timeout]) : timeout;
  try {
    response = await transport(`/api${path}`, { ...init, signal, cache: "no-store", headers: { "Content-Type": "application/json", ...init.headers } });
  } catch (error) {
    if (init.signal?.aborted) throw error;
    if (timeout.aborted) throw new Error("The TwinRun server took too long to respond. Try again in a moment.");
    throw new Error("Cannot reach the TwinRun server. Check the backend connection and try again.");
  }
  if (!response.ok) {
    let detail = `Server returned ${response.status}. Try again or check the backend logs.`;
    try {
      const body = await response.json();
      const value = body.detail ?? body.error ?? body.message;
      if (value) detail = typeof value === "string" ? value : JSON.stringify(value);
    } catch { /* Keep a readable error for proxy failures. */ }
    throw Object.assign(new Error(detail), { status: response.status });
  }
  return response.json() as Promise<T>;
}

export async function readFiles(files: File[], mode: "text" | "bytes" = "text"): Promise<Record<string, string>> {
  const result: Record<string, string> = {};
  for (const file of files) {
    if (file.size > MAX_BYTES) throw new Error(`${file.name} is over 1 MB.`);
    if (Object.hasOwn(result, file.name)) throw new Error(`Duplicate filename: ${file.name}. Rename one file first.`);
    let text: string;
    if (mode === "bytes") {
      const bytes = new Uint8Array(await file.arrayBuffer());
      const chunks: string[] = [];
      // Direct byte ordinals preserve the backend's latin1 string contract.
      // TextDecoder("latin1") would incorrectly map 0x80–0x9f as Windows-1252.
      for (let offset = 0; offset < bytes.length; offset += 8192) {
        chunks.push(String.fromCharCode(...bytes.subarray(offset, offset + 8192)));
      }
      text = chunks.join("");
    } else {
      text = await file.text();
      if (text.includes("\0")) throw new Error(`${file.name} looks like a binary file. Use text files.`);
    }
    result[file.name] = text;
  }
  return result;
}

export function validateDecision(sensitive: boolean, decision: Decision): string | null {
  if (!decision.reviewer.trim()) return "Enter the reviewer’s name.";
  if (!decision.reason.trim()) return "Record the reason for this decision.";
  if (sensitive && decision.kind !== "rejected" && !decision.signoff) return "Sensitive code requires explicit signoff before approval.";
  if (decision.kind === "edited" && !decision.python?.trim()) return "Python cannot be empty.";
  return null;
}

export async function pollRun(id: string, onUpdate: (run: Run) => void, signal: AbortSignal, transport: typeof fetch = fetch, interval = 1000): Promise<Run> {
  let failures = 0;
  while (!signal.aborted) {
    let run: Run;
    try {
      run = await api<Run>(`/runs/${encodeURIComponent(id)}`, { signal }, transport);
      failures = 0;
    } catch (error) {
      // Retry transient errors with backoff; stop on abort or a missing run.
      if (signal.aborted || (error as { status?: number })?.status === 404 || ++failures > 5) throw error;
      await new Promise<void>((resolve) => setTimeout(resolve, Math.min(5000, interval * 2 ** failures)));
      continue;
    }
    onUpdate(run);
    if (run.status === "failed") throw new Error(run.error || `Run failed during ${run.stage}. Check the evidence and try again.`);
    if (run.status === "completed") return run;
    await new Promise<void>((resolve, reject) => {
      const done = () => { signal.removeEventListener("abort", abort); resolve(); };
      const timer = setTimeout(done, interval);
      const abort = () => { clearTimeout(timer); reject(new DOMException("Polling stopped", "AbortError")); };
      signal.addEventListener("abort", abort, { once: true });
    });
  }
  throw new DOMException("Polling stopped", "AbortError");
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong. Please try again.";
}

export async function downloadEvidence(id: string) {
  const response = await fetch(`/api/runs/${encodeURIComponent(id)}/pack`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Evidence download failed (${response.status}). Try again.`);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url; link.download = `twinrun-${id}-evidence.zip`; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
