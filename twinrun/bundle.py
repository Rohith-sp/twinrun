"""One JSON view of a run directory, for the dashboard.

The same function serves recorded runs (exported to static files for a
backend-less deployment) and live runs (GET /api/runs/{id}/bundle), so the
dashboard reads one shape either way. Nothing here re-derives a verdict:
every field is copied from artifacts the pipeline already wrote.
"""

import difflib
import json
from pathlib import Path

OUTPUT_LIMIT = 64 * 1024
LEDGER_DROP = {"config", "module", "run_id"}
ANALYSIS_KEEP = ("expanded_source", "source_map", "paragraphs", "hazards", "calls", "fallthrough",
                 "unsupported", "data_tree", "files", "input_layouts", "layout_complete", "conditions")


def _json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def _lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text().splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows


def _clip(text: str) -> dict:
    text = text or ""
    return {"text": text[:OUTPUT_LIMIT], "truncated": len(text) > OUTPUT_LIMIT, "bytes": len(text.encode("latin1", "replace"))}


def _execution(path: Path):
    data = _json(path)
    if not data:
        return None
    return {"status": data.get("status"), "exit_code": data.get("exit_code"),
            "deleted_files": data.get("deleted_files", []),
            "stdout": _clip(data.get("stdout", "")), "stderr": _clip(data.get("stderr", "")),
            "files": {name: _clip(text) for name, text in (data.get("files") or {}).items()}}


def _corpus(folder: Path) -> dict:
    if not folder.is_dir():
        return {}
    files = {}
    for item in sorted(folder.iterdir()):
        if item.is_file() and not item.name.startswith("corpus."):
            files[item.name] = _clip(item.read_bytes().decode("latin1"))
    return {"files": files, "sha256": (folder / "corpus.sha256").read_text().strip() if (folder / "corpus.sha256").exists() else None}


def run_bundle(folder: Path, *, label: dict | None = None) -> dict:
    folder = Path(folder)
    state = _json(folder / "state.json", {})
    result = _json(folder / "result.json")
    if result:
        # Each function repeats the module's differences; keep them once, at the top.
        result = {**result, "functions": [{k: v for k, v in f.items() if k != "diffs"} for f in result.get("functions", [])]}
    analysis = _json(folder / "analysis.json")
    if analysis:
        analysis = {k: analysis[k] for k in ANALYSIS_KEEP if k in analysis}
    program = (folder / "translation/program.py").read_text() if (folder / "translation/program.py").exists() else None
    mutation = _json(folder / "mutation/results.json")
    if mutation and program:
        original = program.splitlines()
        for mutant in mutation.get("mutants", []):
            code = mutant.pop("python", "") or ""
            mutant["diff"] = "\n".join(difflib.unified_diff(original, code.splitlines(), "translation", mutant.get("id", "mutant"), n=2, lineterm=""))
    oracle = _json(folder / "diff/oracle.json") or {}
    holdout_oracle = _json(folder / "diff/holdout_oracle.json") or {}
    provenance = _json(folder / "provenance.json", {})
    config = _json(folder / "config.json", {})
    return {
        "id": state.get("id", folder.name),
        "label": label or {},
        "status": state.get("status"), "stage": state.get("stage"), "error": state.get("error"),
        "replayed": state.get("replayed"),
        "config": {k: config.get(k) for k in ("model", "provider", "repair_model", "max_mutants", "max_repair_attempts",
                                               "seed", "max_generated_records", "request_timeout") if k in config},
        "provenance": {k: provenance.get(k) for k in ("module", "source_sha256", "corpus_sha256", "holdout_sha256",
                                                      "translation_origin", "translation_sha256", "model_id",
                                                      "license", "source_url", "claim") if k in provenance},
        "ledger": [{k: v for k, v in row.items() if k not in LEDGER_DROP} for row in _lines(folder / "ledger.jsonl")],
        "decisions": _lines(folder / "decisions.jsonl"),
        "analysis": analysis,
        "result": result,
        "diff": {"train": _json(folder / "diff/diff.json"), "holdout": _json(folder / "diff/holdout.json")},
        "outputs": {
            "train": {"oracle": _execution(folder / "diff/oracle.json"), "python": _execution(folder / "diff/python.json")},
            "holdout": {"oracle": _execution(folder / "diff/holdout_oracle.json"), "python": _execution(folder / "diff/holdout_python.json")},
        },
        "trace": {"train": (oracle.get("trace") or {}).get("hits"), "holdout": (holdout_oracle.get("trace") or {}).get("hits")},
        "corpus": {"train": _corpus(folder / "corpus"), "holdout": _corpus(folder / "holdout")},
        "translation": {"program": program, "functions": _json(folder / "translation/functions.json", [])},
        "mutation": mutation,
        "source": (folder / "source.cbl").read_text() if (folder / "source.cbl").exists() else None,
    }
