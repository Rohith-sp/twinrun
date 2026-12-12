import { useMemo, useSyncExternalStore } from "react";
export { MAX_BYTES } from "./api";
export type { Source } from "./api";
import type { Source } from "./api";

const KEY = "twinrun.source.v2";
const RUN_KEY = "twinrun.run.v1";
export function saveSource(source: Source) {
  sessionStorage.setItem(KEY, JSON.stringify(source));
  sessionStorage.removeItem(RUN_KEY);
  window.dispatchEvent(new Event("twinrun-change"));
}
export function saveRun(id: string) {
  sessionStorage.setItem(RUN_KEY, id);
  window.dispatchEvent(new Event("twinrun-change"));
}
export function clearSource() {
  sessionStorage.removeItem(KEY);
  sessionStorage.removeItem(RUN_KEY);
  window.dispatchEvent(new Event("twinrun-change"));
}
const subscribe = (notify: () => void) => {
  window.addEventListener("twinrun-change", notify);
  window.addEventListener("storage", notify);
  return () => { window.removeEventListener("twinrun-change", notify); window.removeEventListener("storage", notify); };
};
function stored(key: string) { try { return sessionStorage.getItem(key); } catch { return null; } }
export function useSource(): Source | null | undefined {
  const raw = useSyncExternalStore(subscribe, () => stored(KEY), () => undefined);
  return useMemo(() => {
    if (raw === undefined) return undefined;
    try { return raw ? JSON.parse(raw) as Source : null; } catch { return null; }
  }, [raw]);
}
export function useRunId(): string | null | undefined {
  return useSyncExternalStore(subscribe, () => stored(RUN_KEY), () => undefined);
}
