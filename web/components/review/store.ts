"use client";

import { useSyncExternalStore } from "react";

export type DecisionKind = "accepted" | "edited" | "rejected";
export interface Decision { kind: DecisionKind; python?: string; at: string }
export type Decisions = Readonly<Record<string, Decision>>;

const KEY = "twinrun.review.v1";
const EMPTY: Decisions = Object.freeze({});
const KINDS: readonly string[] = ["accepted", "edited", "rejected"];
const listeners = new Set<() => void>();

let lastRaw: string | null | undefined;
let cache: Decisions = EMPTY;
let memory: Decisions | null = null; // used when localStorage is unavailable

function parse(raw: string | null): Decisions {
  if (!raw) return EMPTY;
  try {
    const v: unknown = JSON.parse(raw);
    if (!v || typeof v !== "object") return EMPTY;
    const out: Record<string, Decision> = {};
    for (const [id, d] of Object.entries(v as Record<string, unknown>)) {
      const x = d as Partial<Decision> | null;
      if (!x || typeof x.kind !== "string" || !KINDS.includes(x.kind)) continue;
      out[id] = {
        kind: x.kind as DecisionKind,
        at: typeof x.at === "string" ? x.at : "",
        ...(typeof x.python === "string" ? { python: x.python } : {}),
      };
    }
    return out;
  } catch {
    return EMPTY;
  }
}

function getSnapshot(): Decisions {
  if (memory) return memory;
  let raw: string | null = null;
  try { raw = window.localStorage.getItem(KEY); } catch { return cache; }
  if (raw !== lastRaw) { lastRaw = raw; cache = parse(raw); }
  return cache;
}

function getServerSnapshot(): Decisions { return EMPTY; }

function emit() { listeners.forEach((l) => l()); }

function subscribe(cb: () => void) {
  listeners.add(cb);
  const onStorage = (e: StorageEvent) => { if (e.key === KEY || e.key === null) cb(); };
  window.addEventListener("storage", onStorage);
  return () => { listeners.delete(cb); window.removeEventListener("storage", onStorage); };
}

export function writeDecisions(next: Decisions) {
  const raw = JSON.stringify(next);
  try {
    window.localStorage.setItem(KEY, raw);
    memory = null;
  } catch {
    memory = next;
  }
  emit();
}

export function clearDecisions() {
  try { window.localStorage.removeItem(KEY); } catch { /* storage unavailable */ }
  memory = null;
  lastRaw = undefined;
  cache = EMPTY;
  emit();
}

export function useDecisions(): Decisions {
  return useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
}
