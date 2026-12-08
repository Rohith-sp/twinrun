"use client";
import { useRef, useState } from "react";
import { useRouter } from "next/navigation";
import Stepper from "@/components/flow/Stepper";
import { MAX_BYTES, SAMPLE_SOURCE, saveSource, type Source } from "@/lib/flow";
import s from "@/components/flow/flow.module.css";

export default function UploadPage() {
  const router = useRouter();
  const input = useRef<HTMLInputElement>(null);
  const [src, setSrc] = useState<Source | null>(null);
  const [over, setOver] = useState(false);
  const [err, setErr] = useState("");

  async function take(file: File | undefined) {
    if (!file) return;
    setErr("");
    if (file.size > MAX_BYTES) return setErr("File is over 1 MB. Upload a single program.");
    if (!/\.(cbl|cob|cobol|txt)$/i.test(file.name)) return setErr("Use a .cbl, .cob or .cobol file.");
    const text = await file.text();
    if (text.includes("\u0000")) return setErr("This looks like a binary file, not COBOL source.");
    setSrc({ name: file.name, text, sample: false });
  }
  function next() { if (src) { saveSource(src); router.push("/analyze"); } }
  const lines = src?.text.split(/\r?\n/) ?? [];

  return (
    <>
      <Stepper current={0} />
      <main className={s.page}>
        <div className={s.head}>
          <h1>Upload a COBOL program</h1>
          <p>One batch program, up to 1 MB. Analysis runs in your browser. Nothing is sent to a server in this build.</p>
        </div>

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
            <button type="button" className="btn ghost" onClick={() => { setErr(""); setSrc(SAMPLE_SOURCE); }}>Use sample program</button>
          </div>
          <input ref={input} className={s.hidden} type="file" accept=".cbl,.cob,.cobol,.txt" onChange={(e) => void take(e.target.files?.[0])} aria-label="COBOL source file" />
        </div>
        {err && <p className={s.err} role="alert">{err}</p>}

        {src && (
          <>
            <div className={s.code}>
              <div className={s.codeHead}><span>{src.name}</span><span>{lines.length} lines{src.sample ? " · sample" : ""}</span></div>
              <pre className={s.codeBody}>
                {lines.slice(0, 200).map((l, i) => <div key={i} className={s.ln}><i>{i + 1}</i><span>{l}</span></div>)}
                {lines.length > 200 && <div className={s.ln}><i>…</i><span>{lines.length - 200} more lines</span></div>}
              </pre>
            </div>
            <div className={s.actions}>
              <button type="button" className="btn" onClick={next}>Continue to analysis</button>
            </div>
          </>
        )}
      </main>
    </>
  );
}
