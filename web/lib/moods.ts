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
    return /compil|cobc|unsupported cobol/i.test(s.error ?? "") ? { cob: "alarm", pie: null } : { cob: "happy", pie: "alarm" };
  }
  if (s.status === "completed") {
    return s.matched !== undefined && s.total !== undefined && s.matched < s.total ? { cob: "happy", pie: "alarm" } : { cob: "proud", pie: "proud" };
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
