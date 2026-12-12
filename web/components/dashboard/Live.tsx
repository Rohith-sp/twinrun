"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import s from "@/app/dashboard/dashboard.module.css";
import type { Bundle, DemoIndex } from "./types";
import { PRESETS, preset } from "./providers";
import { fetchModels, health, liveBundle, loadRecorded, saveSettings, startRun, type Health, type ModelInfo, type Settings } from "./data";
import { Panel, RCBadge } from "./ui";
import { jobRC, steps } from "./steps";

type Props = { index: DemoIndex; settings: Settings; setSettings: (s: Settings) => void; onBundle: (b: Bundle, done: boolean) => void };

export function Live({ index, settings, setSettings, onBundle }: Props) {
  const [checked, setChecked] = useState<{ url: string; health: Health | null } | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [modelError, setModelError] = useState("");
  const [loadingModels, setLoadingModels] = useState(false);
  const [job, setJob] = useState<{ module: string; repair: boolean; mutation: boolean; generate: boolean }>({ module: Object.keys(index.modules)[0] ?? "", repair: true, mutation: true, generate: true });
  const [upload, setUpload] = useState<{ name: string; source: string; copybooks: Record<string, string>; inputs: Record<string, string> } | null>(null);
  const [running, setRunning] = useState<{ id: string; bundle: Bundle | null } | null>(null);
  const [error, setError] = useState("");
  const p = preset(settings.preset);
  const update = (patch: Partial<Settings>) => { const next = { ...settings, ...patch }; setSettings(next); saveSettings(next); };

  useEffect(() => {
    let on = true;
    const url = settings.backendUrl;
    const t = setTimeout(() => health(settings).then((h) => on && setChecked({ url, health: h })), 300);
    return () => { on = false; clearTimeout(t); };
  }, [settings.backendUrl]); // eslint-disable-line react-hooks/exhaustive-deps
  const conn: Health | null | "checking" = checked?.url === settings.backendUrl ? checked.health : "checking";

  const suggestions = useMemo(() => {
    const ids = new Set(models.map((m) => m.id));
    return [...models, ...p.suggested.filter((id) => !ids.has(id)).map((id): ModelInfo => ({ id, label: "suggested" }))];
  }, [models, p]);

  const getModels = async () => {
    setLoadingModels(true); setModelError("");
    try {
      const list = await fetchModels(settings);
      setModels(list);
      if (!list.length) setModelError("The provider returned no models for this key. Type a model name instead.");
      else if (!settings.model) update({ model: list[0].id });
    } catch (e) {
      setModels([]); setModelError(e instanceof Error ? e.message : String(e));
    } finally { setLoadingModels(false); }
  };

  const poll = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (poll.current) clearTimeout(poll.current); }, []);

  const submit = async () => {
    setError("");
    if (!settings.model.trim()) return setError("Choose or type a model name.");
    if (!settings.apiKey.trim() && !p.keyOptional) return setError(`Enter your ${p.label} API key. It is sent with this run only and never stored on the server.`);
    let sub = upload;
    if (!sub) {
      const m = index.modules[job.module];
      const ref = await loadRecorded(m.reference);
      if (!ref.source) return setError("The recorded module has no source to submit.");
      sub = { name: "program.cbl", source: ref.source, copybooks: m.copybooks, inputs: m.seed_inputs };
    }
    try {
      const id = await startRun(settings, { ...sub, repair: job.repair, mutation: job.mutation, generate_inputs: job.generate });
      setRunning({ id, bundle: null });
      const tick = async () => {
        try {
          const b = await liveBundle(settings, id);
          const done = b.status === "completed" || b.status === "failed";
          setRunning({ id, bundle: b });
          onBundle(b, done);
          if (!done) poll.current = setTimeout(tick, 1500);
        } catch (e) {
          setError(e instanceof Error ? e.message : String(e));
          poll.current = setTimeout(tick, 4000);
        }
      };
      tick();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const readFiles = async (files: FileList | null, kind: "source" | "copybooks" | "inputs") => {
    if (!files?.length) return;
    const entries = await Promise.all([...files].map(async (f) => [f.name, new TextDecoder("latin1").decode(await f.arrayBuffer())] as [string, string]));
    setUpload((u) => {
      const base = u ?? { name: "", source: "", copybooks: {}, inputs: {} };
      if (kind === "source") return { ...base, name: entries[0][0], source: entries[0][1] };
      return { ...base, [kind]: { ...base[kind], ...Object.fromEntries(entries) } };
    });
  };

  const connected = conn && conn !== "checking";
  return (
    <div style={{ display: "grid", gap: 20 }}>
      <Panel title="1 · Backend" extra={conn === "checking" ? <span className={s.muted}>checking…</span> : connected ? <span className={s.okText}>connected</span> : <span className={s.red}>not reachable</span>}>
        <div className={s.formGrid}>
          <label className={s.field}><span>TwinRun API URL</span>
            <input className={s.input} placeholder="blank: this site's /api (TWINRUN_API_URL)" value={settings.backendUrl} onChange={(e) => update({ backendUrl: e.target.value })} spellCheck={false} />
            <small>The backend runs GnuCOBOL and your Python in Docker, so it cannot run on Vercel. Start it with <code>make api</code> on any Docker host; set <code>TWINRUN_CORS_ORIGINS</code> to this site&apos;s origin when calling it directly.</small>
          </label>
          <div className={s.info}>{connected
            ? <>Backend is up. Default provider on the server: <code>{(conn as Health).provider ?? "none"}</code>. The key you enter below overrides it for your run only.</>
            : <>Without a backend, everything else on this dashboard still works from the recorded runs. Live runs need the backend.</>}</div>
        </div>
      </Panel>

      <Panel title="2 · Model">
        <div className={s.formGrid}>
          <label className={s.field}><span>Provider</span>
            <select className={s.select} value={settings.preset} onChange={(e) => { setModels([]); setModelError(""); update({ preset: e.target.value, baseUrl: "", model: "" }); }}>
              {PRESETS.map((x) => <option key={x.id} value={x.id}>{x.label}</option>)}
            </select>
          </label>
          <label className={s.field}><span>API key</span>
            <input className={s.input} type="password" autoComplete="off" spellCheck={false} placeholder={p.keyHint} value={settings.apiKey} onChange={(e) => update({ apiKey: e.target.value })} />
            <small>Sent only with your request; never stored on the server.</small>
          </label>
          {p.backend !== "gemini" && p.backend !== "anthropic" && (
            <label className={s.field}><span>Base URL</span>
              <input className={s.input} spellCheck={false} placeholder={p.baseUrl ?? "https://…/v1"} value={settings.baseUrl} onChange={(e) => update({ baseUrl: e.target.value })} />
              <small>{p.baseUrl ? `Default ${p.baseUrl}` : "Any OpenAI-compatible /v1 endpoint."}</small>
            </label>
          )}
          <div className={s.field}><label htmlFor="twinrun-model">Model</label>
            <div className={s.row} style={{ flexWrap: "nowrap" }}>
              <input id="twinrun-model" className={s.input} list="twinrun-models" spellCheck={false} placeholder="type or pick a model id" value={settings.model} onChange={(e) => update({ model: e.target.value })} />
              <datalist id="twinrun-models">{suggestions.map((m) => <option key={m.id} value={m.id}>{m.label ?? ""}{m.context ? ` · ${Math.round(m.context / 1000)}k context` : ""}</option>)}</datalist>
              <button type="button" className={s.btn} onClick={getModels} disabled={loadingModels || (!settings.apiKey && !p.keyOptional)}>{loadingModels ? "Fetching…" : "Fetch models"}</button>
            </div>
            <small>{modelError ? <span className={s.red}>{modelError}</span> : models.length ? `${models.length} models available to this key. Start typing to filter.` : "Fetch the list your key can use, or type any model id."}</small>
          </div>
          <label className={s.check}><input type="checkbox" checked={settings.remember} onChange={(e) => update({ remember: e.target.checked })} />Remember the key in this browser tab until it closes</label>
        </div>
      </Panel>

      <Panel title="3 · Job">
        <div className={s.formGrid}>
          <label className={s.field}><span>Module</span>
            <select className={s.select} value={upload ? "upload" : job.module} onChange={(e) => { if (e.target.value !== "upload") { setUpload(null); setJob({ ...job, module: e.target.value }); } }}>
              {Object.entries(index.modules).map(([k, m]) => <option key={k} value={k}>{m.title}</option>)}
              {upload && <option value="upload">Uploaded: {upload.name || "files"}</option>}
            </select>
          </label>
          <div className={s.field}><span>Or upload your own</span>
            <div className={s.row}>
              <label className={s.btn}>COBOL source<input type="file" accept=".cbl,.cob,.CBL,.txt" hidden onChange={(e) => readFiles(e.target.files, "source")} /></label>
              <label className={s.btn}>Copybooks<input type="file" multiple hidden onChange={(e) => readFiles(e.target.files, "copybooks")} /></label>
              <label className={s.btn}>Seed inputs<input type="file" multiple hidden onChange={(e) => readFiles(e.target.files, "inputs")} /></label>
            </div>
            {upload && <small>{upload.name || "no source yet"} · {Object.keys(upload.copybooks).length} copybooks · {Object.keys(upload.inputs).length} input files. Only upload public, self-written or synthetic source.</small>}
          </div>
          <label className={s.check}><input type="checkbox" checked={job.generate} onChange={(e) => setJob({ ...job, generate: e.target.checked })} />Generate boundary records and hold a quarter out</label>
          <label className={s.check}><input type="checkbox" checked={job.repair} onChange={(e) => setJob({ ...job, repair: e.target.checked })} />Repair loop</label>
          <label className={s.check}><input type="checkbox" checked={job.mutation} onChange={(e) => setJob({ ...job, mutation: e.target.checked })} />Mutation testing</label>
        </div>
        <div className={s.row} style={{ marginTop: 16 }}>
          <button type="button" className={`${s.btn} ${s.btnPrimary}`} onClick={submit} disabled={!connected || (!!running && running.bundle?.status !== "completed" && running.bundle?.status !== "failed")}>Submit job</button>
          {!connected && <span className={s.muted}>Connect a backend to submit.</span>}
        </div>
        {error && <div className={s.alert} style={{ marginTop: 12 }} role="alert">{error}</div>}
      </Panel>

      {running && (
        <Panel title={`Job ${running.id.slice(0, 8)}`} extra={running.bundle ? <RCBadge rc={jobRC(steps(running.bundle))} word /> : <span className={s.muted}>queued</span>}>
          {running.bundle ? (
            <table className={s.table}><tbody>{steps(running.bundle).map((st) => (
              <tr key={st.id}><td className={s.code}>{st.number} {st.name}</td><td><RCBadge rc={st.rc} /></td><td>{st.summary}</td></tr>
            ))}</tbody></table>
          ) : <p className={s.muted}>Waiting for the backend…</p>}
          {running.bundle?.status === "running" || running.bundle?.status === "queued" ? <p className={s.note}>Now at {running.bundle.stage}. The job opens in the step view as it runs.</p> : null}
        </Panel>
      )}
    </div>
  );
}
