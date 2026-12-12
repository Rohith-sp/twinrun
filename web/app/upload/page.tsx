"use client";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Stepper from "@/components/flow/Stepper";
import { MAX_BYTES, saveSource, type Source } from "@/lib/flow";
import { api, errorMessage, readFiles, type Sample } from "@/lib/api";
import FlowHead from "@/components/flow/FlowHead";
import { uploadMoods } from "@/lib/moods";
import s from "@/components/flow/flow.module.css";

export default function UploadPage() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [src, setSrc] = useState<Source | null>(null);
  const [over, setOver] = useState(false);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState("Checking server connection…");
  useEffect(() => {
    const controller = new AbortController();
    api<{ model_configured: boolean; credentials_configured: boolean }>("/health", { signal: controller.signal })
      .then((status) => setHealth(`Server connected · ${status.model_configured && status.credentials_configured ? "live model configured" : "live model not configured; use sample replay"}`))
      .catch(() => { if (!controller.signal.aborted) setHealth("Server unavailable. Start the backend or check the connection before continuing."); });
    return () => controller.abort();
  }, []);

  async function take(file: File | undefined) {
    if (!file) return;
    setErr("");
    if (file.size > MAX_BYTES) return setErr("File is over 1 MB. Upload a single program.");
    if (!/\.(cbl|cob|cobol|txt)$/i.test(file.name)) return setErr("Use a .cbl, .cob or .cobol file.");
    try {
      const files = await readFiles([file]);
      if (!files[file.name].trim()) throw new Error("The source file is empty. Choose a COBOL program.");
      setSrc({ name: file.name, text: files[file.name], sample: false, copybooks: {}, inputs: {} });
    } catch (error) { setErr(errorMessage(error)); }
  }
  async function sample() {
    setBusy(true); setErr("");
    try {
      const data = await api<Sample>("/sample");
      setSrc({ name: data.name, text: data.source, sample: true, copybooks: data.copybooks, inputs: data.inputs, publicSource: true });
    } catch (error) { setErr(errorMessage(error)); }
    finally { setBusy(false); }
  }
  async function supporting(kind: "copybooks" | "inputs", files: FileList | null) {
    if (!src || !files) return;
    try {
      const loaded = await readFiles(Array.from(files), kind === "inputs" ? "bytes" : "text");
      setSrc({ ...src, [kind]: { ...src[kind], ...loaded } }); setErr("");
    } catch (error) { setErr(errorMessage(error)); }
  }
  function next() {
    if (!src) return;
    try { saveSource(src); router.push("/analyze"); }
    catch { setErr("Browser session storage is full or unavailable. Remove some supporting files and try again."); }
  }
  const lines = src?.text.split(/\r?\n/) ?? [];

  return (
    <>
      <Stepper current={0} />
      <main className={s.page}>
        <FlowHead title="Upload a COBOL program" cob={uploadMoods({ error: !!err, loaded: !!src }).cob}>
          <p>One fixed-format batch program, up to 1 MB per file. Add its copybooks and seed inputs. Analysis and execution run on the TwinRun server.</p>
          <p className={s.connection} role="status">{health}</p>
        </FlowHead>

        <div
          className={s.drop}
          data-over={over || undefined}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); void take(e.dataTransfer.files[0]); }}
        >
          <strong>Drop a .cbl file here</strong>
          <p>or choose one from disk</p>
          <div className={s.actions}>
            <button type="button" className="btn" onClick={() => input.current?.click()}>Choose file</button>
            <button type="button" className="btn ghost" disabled={busy} onClick={() => void sample()}>{busy ? "Loading sample…" : "Use sample program"}</button>
          </div>
          <input ref={input} className={s.hidden} type="file" accept=".cbl,.cob,.cobol,.txt" onChange={(e) => void take(e.target.files?.[0])} aria-label="COBOL source file" />
        </div>
        {err && <p className={s.err} role="alert">{err}</p>}

        {src && (
          <>
            <section className={s.panel}>
              <h2>Copybooks and seed inputs</h2>
              <div className={s.form}>
                <label>Copybooks <input type="file" multiple accept=".cpy,.cbl,.cob,.txt" onChange={(e) => void supporting("copybooks", e.target.files)} /></label>
                <p>Keep the filenames used by COPY statements. Files are sent as source text.</p>
                {Object.keys(src.copybooks ?? {}).map((name) => <div className={s.fileRow} key={name}><span>{name}</span><button type="button" className="btn ghost sm" onClick={() => { const books = { ...src.copybooks }; delete books[name]; setSrc({ ...src, copybooks: books }); }}>Remove copybook</button></div>)}
                <label>Seed input files <input type="file" multiple onChange={(e) => void supporting("inputs", e.target.files)} /></label>
                <p>Use the filenames expected by the program’s SELECT / ASSIGN declarations. Seed bytes are preserved exactly, including packed and fixed-sequential data.</p>
                {Object.keys(src.inputs ?? {}).map((name) => <div className={s.fileRow} key={name}><span>{name}</span><button type="button" className="btn ghost sm" onClick={() => { const inputs = { ...src.inputs }; delete inputs[name]; setSrc({ ...src, inputs }); }}>Remove seed</button></div>)}
                <label className={s.check}><input type="checkbox" checked={!!src.publicSource} onChange={(e) => setSrc({ ...src, publicSource: e.target.checked })} />I confirm all uploaded source and inputs are public and contain no confidential or personal data.</label>
                <p>Translation may send source to the configured model gateway. Do not upload proprietary programs.</p>
              </div>
            </section>
            <div className={s.code}>
              <div className={s.codeHead}><span>{src.name}</span><span>{lines.length} lines{src.sample ? " · sample" : ""}</span></div>
              <pre className={s.codeBody}>
                {lines.slice(0, 200).map((l, i) => <div key={i} className={s.ln}><i>{i + 1}</i><span>{l}</span></div>)}
                {lines.length > 200 && <div className={s.ln}><i>…</i><span>{lines.length - 200} more lines</span></div>}
              </pre>
            </div>
            <div className={s.actions}>
              <button type="button" className="btn" disabled={!src.publicSource} onClick={next}>Continue to analysis</button>
            </div>
          </>
        )}
      </main>
    </>
  );
}
