import type { Bundle, DemoIndex } from "./types";
import { preset } from "./providers";

/** Recorded runs ship as static files, so the dashboard works on Vercel with no backend. */
const cache = new Map<string, Promise<unknown>>();
function once<T>(key: string, load: () => Promise<T>): Promise<T> {
  if (!cache.has(key)) cache.set(key, load().catch((e) => { cache.delete(key); throw e; }));
  return cache.get(key) as Promise<T>;
}

async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, { signal: AbortSignal.timeout(20_000), ...init });
  } catch {
    throw new Error(`${url.split("?")[0]} could not be loaded. Check the connection and retry.`);
  }
  if (!response.ok) {
    let detail = "";
    try { detail = (await response.json()).detail ?? ""; } catch { /* not JSON */ }
    throw new Error(typeof detail === "string" && detail ? detail : `${url.split("?")[0]} returned ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export const loadIndex = () => once("index", () => getJson<DemoIndex>("/demo/index.json"));
export const loadRecorded = (key: string) => once(`run:${key}`, () => getJson<Bundle>(`/demo/runs/${encodeURIComponent(key)}.json`));

/* ---------- Live backend ---------- */

export type Settings = {
  backendUrl: string; preset: string; apiKey: string; baseUrl: string; model: string; remember: boolean;
};
export const DEFAULT_SETTINGS: Settings = { backendUrl: "", preset: "gemini", apiKey: "", baseUrl: "", model: "", remember: false };

/** Keys stay in this browser: sessionStorage only when the user asks to remember them. */
export function loadSettings(): Settings {
  if (typeof window === "undefined") return DEFAULT_SETTINGS;
  try {
    const base = JSON.parse(localStorage.getItem("twinrun.settings") ?? "{}");
    const key = sessionStorage.getItem("twinrun.key") ?? "";
    return { ...DEFAULT_SETTINGS, ...base, apiKey: key };
  } catch {
    return DEFAULT_SETTINGS;
  }
}
export function saveSettings(s: Settings) {
  const { apiKey, ...rest } = s;
  localStorage.setItem("twinrun.settings", JSON.stringify(rest));
  if (s.remember && apiKey) sessionStorage.setItem("twinrun.key", apiKey);
  else sessionStorage.removeItem("twinrun.key");
}

const api = (s: Settings, path: string) => `${s.backendUrl.replace(/\/$/, "")}/api${path}`;

export type Health = { status: string; provider: string | null; model_configured: boolean; credentials_configured: boolean };
export async function health(s: Settings): Promise<Health | null> {
  try {
    return await getJson<Health>(api(s, "/health"), { cache: "no-store", signal: AbortSignal.timeout(4000) });
  } catch {
    return null;
  }
}

export type Submission = {
  name: string; source: string; copybooks: Record<string, string>; inputs: Record<string, string>;
  repair: boolean; mutation: boolean; generate_inputs: boolean;
};
export async function startRun(s: Settings, sub: Submission): Promise<string> {
  const p = preset(s.preset);
  const llm = { provider: p.backend, model: s.model.trim(), api_key: s.apiKey.trim(), base_url: (s.baseUrl || p.baseUrl || "").trim() };
  const body = { ...sub, public_source: true, llm: p.backend === "gemini" || p.backend === "anthropic" ? { ...llm, base_url: s.baseUrl.trim() } : llm };
  const r = await getJson<{ id: string }>(api(s, "/runs"), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  return r.id;
}
export const runState = (s: Settings, id: string) =>
  getJson<{ status: Bundle["status"]; stage: string; error?: string }>(api(s, `/runs/${encodeURIComponent(id)}`), { cache: "no-store" });
export const liveBundle = (s: Settings, id: string) => getJson<Bundle>(api(s, `/runs/${encodeURIComponent(id)}/bundle`), { cache: "no-store" });
export const packUrl = (s: Settings, id: string) => api(s, `/runs/${encodeURIComponent(id)}/pack`);

export type ModelInfo = { id: string; label?: string; context?: number };
export async function fetchModels(s: Settings): Promise<ModelInfo[]> {
  const r = await fetch("/llm/models", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ preset: s.preset, apiKey: s.apiKey, baseUrl: s.baseUrl }),
  });
  const data = await r.json().catch(() => ({ error: `HTTP ${r.status}` }));
  if (!r.ok) throw new Error(data.error ?? `HTTP ${r.status}`);
  return data.models;
}
