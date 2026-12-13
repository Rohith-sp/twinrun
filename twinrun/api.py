"""Local API for the review UI. Bind to loopback; do not expose without auth."""

import ast
import io
import json
import os
import hmac
import ipaddress
import re
import socket
import threading
import uuid
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from twinrun.analyze import analyze
from twinrun.engine import Pipeline, ROOT, write_json
from twinrun.evidence import append_decision, generate_report
from twinrun.pipeline import safe_name, load_corpus


def check_llm_url(url):
    """Refuse LLM base URLs that would make the backend call into its own network."""
    from urllib.parse import urlsplit
    if not url:
        return
    parts = urlsplit(url)
    if parts.scheme != "https" and os.getenv("TWINRUN_ALLOW_HTTP_LLM") != "1":
        raise ValueError("LLM base URL must use https (set TWINRUN_ALLOW_HTTP_LLM=1 for a local proxy)")
    if os.getenv("TWINRUN_ALLOW_HTTP_LLM") == "1":
        return
    host = parts.hostname
    if not host:
        raise ValueError("LLM base URL has no host")
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, parts.port or 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        raise ValueError("LLM base URL host does not resolve") from None
    if any(not ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
        raise ValueError("LLM base URL must point to a public host")


class LLMSettings(BaseModel):
    """Bring-your-own-key settings for one run. Never persisted or logged."""
    provider: Literal["gemini", "anthropic", "groq", "openrouter", "omniroute", "openai-compatible"] = "gemini"
    model: str = Field(default="", max_length=200, pattern=r"^[A-Za-z0-9._:/@-]*$")
    api_key: str = Field(default="", max_length=512, repr=False)
    base_url: str = Field(default="", max_length=300, pattern=r"^(https?://[^\s]*)?$")


class Submission(BaseModel):
    name: str = Field(max_length=128)
    source: str = Field(max_length=1_000_000)
    copybooks: dict[str, str] = Field(default_factory=dict)
    inputs: dict[str, str] = Field(default_factory=dict)
    public_source: Literal[True]
    replay: bool = False
    generate_inputs: bool = True
    model_inputs: bool = False
    mutation: bool = True
    repair: bool = True
    llm: LLMSettings | None = None


class Decision(BaseModel):
    function_id: str = Field(max_length=128)
    kind: Literal["accepted", "edited", "rejected"]
    reviewer: str = Field(min_length=1, max_length=128)
    reason: str = Field(default="", max_length=2000)
    signoff: bool = False
    python: str | None = Field(default=None, max_length=1_000_000)


def validate_submission(request):
    safe_name(request.name)
    if len(request.copybooks) + len(request.inputs) > 32:
        raise ValueError("at most 32 supporting files are allowed")
    for name in [*request.copybooks, *request.inputs]:
        safe_name(name)
    if sum(len(value.encode()) for value in [*request.inputs.values(), *request.copybooks.values()]) > 5_000_000:
        raise ValueError("supporting files exceed 5 MB")
    return analyze(request.source, copybooks=request.copybooks)


def load_sample():
    sample = ROOT / "samples/m1_interest"
    manifest = json.loads((sample / "manifest.json").read_text())
    return {"name": Path(manifest["source"]).name, "source": (sample / manifest["source"]).read_text(),
            "copybooks": {p.name: p.read_text() for p in (sample / manifest["copybooks"]).glob("*") if p.is_file()},
            "inputs": {p.name: p.read_text() for p in (sample / manifest["inputs"]).glob("*") if p.is_file()}}


def create_app(output_root=None):
    root = Path(output_root or os.getenv("TWINRUN_OUTPUT", ROOT / "out"))
    app = FastAPI(title="TwinRun", version="0.1.0")
    origins = [o.strip() for o in os.getenv("TWINRUN_CORS_ORIGINS", "").split(",") if o.strip()]
    if origins:
        # Lets a dashboard on another origin (e.g. Vercel) call this backend directly.
        from fastapi.middleware.cors import CORSMiddleware
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "X-Review-Token"])
    slots = threading.BoundedSemaphore(2)
    locks = {}

    @app.middleware("http")
    async def limit_body(request, call_next):
        # Reject oversized bodies before they are buffered and parsed.
        length = request.headers.get("content-length") or "0"
        if not length.isdigit():
            return Response('{"detail":"invalid Content-Length"}', status_code=400, media_type="application/json")
        if int(length) > 8_000_000:
            return Response('{"detail":"request body exceeds 8 MB"}', status_code=413, media_type="application/json")
        return await call_next(request)

    def locate(run_id):
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise HTTPException(404, "Run not found")
        matches = list(root.glob(f"*/{run_id}/state.json"))
        if not matches:
            raise HTTPException(404, "Run not found")
        return matches[0].parent

    @app.get("/api/health")
    def health():
        from twinrun.gateway import provider_settings
        try:
            provider, _, key_variable, model = provider_settings()
        except ValueError:
            return {"status": "ok", "provider": None, "model_configured": False, "credentials_configured": False}
        return {"status": "ok", "provider": provider, "model_configured": bool(model),
                "credentials_configured": bool(os.getenv(key_variable)) or provider == "omniroute"}

    @app.get("/api/sample")
    def sample():
        return load_sample()

    @app.post("/api/analyze")
    def analyze_source(request: Submission):
        try:
            return validate_submission(request)
        except (ValueError, UnicodeError) as exc:
            raise HTTPException(422, str(exc)) from None

    @app.post("/api/runs", status_code=202)
    def start_run(request: Submission, background: BackgroundTasks):
        try:
            validate_submission(request)
            if request.llm:
                check_llm_url(request.llm.base_url)
        except (ValueError, UnicodeError) as exc:
            raise HTTPException(422, str(exc)) from None
        if not slots.acquire(blocking=False):
            raise HTTPException(429, "Two runs are already active; retry when a slot is available")
        run_id = uuid.uuid4().hex
        run_dir = root / Path(request.name).stem / run_id
        try:
            pipeline = Pipeline(request.name, request.source, request.copybooks, request.inputs,
                                run_dir, public_source=True, replay=request.replay,
                                llm=request.llm.model_dump() if request.llm else None)
        except Exception:
            slots.release()
            raise
        def execute():
            try:
                pipeline.run(mutation=request.mutation, repair=request.repair,
                             generate_inputs=request.generate_inputs, model_inputs=request.model_inputs)
            except Exception:
                # Pipeline persists a redacted error and partial ledger.
                pass
            finally:
                slots.release()
        background.add_task(execute)
        return {"id": run_id, "status": "queued"}

    def read_lines(path):
        # A poll can land mid-append; skip a torn trailing line instead of failing.
        if not path.exists():
            return []
        rows = []
        for line in path.read_text().splitlines():
            try:
                rows.append(json.loads(line)) if line else None
            except ValueError:
                continue
        return rows

    @app.get("/api/runs/{run_id}")
    def get_run(run_id: str):
        folder = locate(run_id)
        state = json.loads((folder / "state.json").read_text())
        for filename, key in (("result.json", "result"), ("analysis.json", "analysis")):
            if (folder / filename).exists():
                state[key] = json.loads((folder / filename).read_text())
        for filename, key in (("ledger.jsonl", "ledger"), ("decisions.jsonl", "decisions")):
            state[key] = read_lines(folder / filename)
        return state

    @app.post("/api/runs/{run_id}/decisions")
    def decide(run_id: str, decision: Decision, x_review_token: str | None = Header(default=None)):
        # Optional shared-secret gate: set TWINRUN_REVIEW_TOKEN so only holders can record decisions.
        required = os.getenv("TWINRUN_REVIEW_TOKEN")
        if required and not hmac.compare_digest(x_review_token or "", required):
            raise HTTPException(401, "Review token required")
        folder = locate(run_id)
        lock = locks.setdefault(run_id, threading.Lock())
        if not lock.acquire(blocking=False):
            raise HTTPException(409, "Review rerun already active")
        try:
            state = json.loads((folder / "state.json").read_text())
            if state["status"] != "completed":
                raise HTTPException(409, "Run must complete before review")
            def rerun(function_id, python):
                request = json.loads((folder / "request.json").read_text())
                previous = (folder / "translation/program.py").read_text()
                tree = ast.parse(previous)
                target = next((node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == function_id), None)
                replacement = ast.parse(python)
                if target is None or len(replacement.body) != 1 or not isinstance(replacement.body[0], ast.FunctionDef) or replacement.body[0].name != function_id:
                    raise ValueError("Edit must contain exactly the selected function")
                tree.body[tree.body.index(target)] = replacement.body[0]
                pipeline = Pipeline(**request, run_dir=folder)
                pipeline.analysis = json.loads((folder / "analysis.json").read_text())
                pipeline.metadata = json.loads((folder / "translation/functions.json").read_text())
                pipeline.inputs = load_corpus(folder / "corpus")
                pipeline.code = ast.unparse(ast.fix_missing_locations(tree)) + "\n"
                pipeline.save_translation("human-edited")
                pipeline.diff()
                pipeline.mutate()
                pipeline.report()
                pipeline.state("completed")
                return next(item for item in pipeline.result["functions"] if item["id"] == function_id)
            row = append_decision(folder, decision.function_id,
                                  {"accepted": "accept", "edited": "edit", "rejected": "reject"}[decision.kind],
                                  decision.reviewer, reason=decision.reason, signoff=decision.signoff,
                                  python=decision.python, rerun=rerun)
            generate_report(folder)
            return row
        except (ValueError, SyntaxError) as exc:
            raise HTTPException(422, str(exc)) from None
        finally:
            lock.release()

    @app.get("/api/runs/{run_id}/bundle")
    def bundle(run_id: str):
        """Every artifact the dashboard shows for one run, in one response."""
        from twinrun.bundle import run_bundle
        return run_bundle(locate(run_id))

    @app.get("/api/runs/{run_id}/pack")
    def download(run_id: str):
        folder = locate(run_id)
        with locks.setdefault(run_id, threading.Lock()):
            generate_report(folder)
        memory = io.BytesIO()
        with zipfile.ZipFile(memory, "w", zipfile.ZIP_DEFLATED) as pack:
            for file in sorted(folder.rglob("*")):
                if file.is_file() and not file.is_symlink() and not file.name.endswith(".tmp"):
                    pack.write(file, str(file.relative_to(folder)))
        return Response(memory.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="twinrun-{run_id}.zip"'})

    return app


app = create_app()
