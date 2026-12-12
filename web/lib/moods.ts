/** Canonical mascot moods per app state; /states renders from the same table. */
export const STATE_MOODS = {
  empty: { cob: "sleepy", pie: null },
  translating: { cob: "thinking", pie: "thinking" },
  compileFailed: { cob: "alarm", pie: null },
  reviewed: { cob: "proud", pie: "proud" },
} as const satisfies Record<string, Moods>;
export type Mood = "happy" | "thinking" | "alarm" | "sleepy" | "proud";
/** `pie: null` means no Python exists yet, so Pie is not shown. */
export type Moods = { cob: Mood; pie: Mood | null };

/** Cob is the COBOL oracle: it alarms only for its own failures. Pie is the translation: it alarms for mismatches. */
export function uploadMoods(s: { error: boolean; loaded: boolean }): Moods {
  return { cob: s.error ? "alarm" : s.loaded ? "happy" : "sleepy", pie: null };
}

export function analyzeMoods(s: { error: boolean; hasSource: boolean; analyzed: boolean; unsupported: number }): Moods {
  if (s.error || (s.analyzed && s.unsupported > 0)) return { cob: "alarm", pie: null };
  return { cob: !s.hasSource ? "sleepy" : !s.analyzed ? "thinking" : "happy", pie: null };
}

export function runMoods(s: { hasSource: boolean; started: boolean; status?: string; error?: string; matched?: number; total?: number }): Moods {
  if (s.status === "failed") {
    // Backend raises "Unsupported COBOL constructs: ..." (engine.py translate()); cobc output is not a distinct error string.
    // Any other failure cause is unknown, so nobody is blamed: Cob stays calm, Pie stays hidden, the error banner speaks.
    if (/^unsupported cobol|compil|cobc/i.test(s.error ?? "")) return { cob: "alarm", pie: null };
    if (/translat|model|gateway/i.test(s.error ?? "")) return { cob: "happy", pie: "alarm" };
    return { cob: "happy", pie: null };
  }
  if (s.status === "completed") {
    if (s.matched === undefined || s.total === undefined) return { cob: "happy", pie: null }; // no evidence, no celebration
    return s.matched < s.total ? { cob: "happy", pie: "alarm" } : { cob: "proud", pie: "proud" };
  }
  if (s.started) return { cob: "thinking", pie: "thinking" };
  return { cob: s.hasSource ? "happy" : "sleepy", pie: null };
}

export function reviewMoods(s: { failed: boolean; ready: boolean; complete: boolean; mismatches: number }): Moods {
  if (s.failed) return { cob: "happy", pie: "alarm" };
  if (s.complete) return { cob: "proud", pie: "proud" };
  if (!s.ready) return { cob: "thinking", pie: "thinking" };
  return s.mismatches > 0 ? { cob: "happy", pie: "alarm" } : { cob: "happy", pie: "happy" };
}
