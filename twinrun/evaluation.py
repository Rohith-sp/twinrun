"""Reproducible five-run comparisons; failures remain part of the evidence."""

import csv
import hashlib
import json
import statistics
import uuid
from collections import defaultdict
from pathlib import Path

from twinrun.cli import files_in
from twinrun.engine import Pipeline, ROOT, write_json
from twinrun.pipeline import freeze_corpus


def summarize_runs(runs):
    groups = defaultdict(list)
    for row in runs:
        groups[(row["module"], row["config"])].append(row)
    result = []
    for (module, config), rows in sorted(groups.items()):
        values = [row["parity_ratio"] for row in rows if row.get("parity_ratio") is not None]
        result.append({"module": module, "config": config, "runs": len(rows),
                       "failures": sum(row["status"] == "failed" for row in rows),
                       "best": max(values) if values else None, "worst": min(values) if values else None,
                       "median": statistics.median(values) if values else None})
    return result


def evaluate(destination: Path, *, replay=False, config_path=None):
    destination.mkdir(parents=True, exist_ok=True)
    config = json.loads(Path(config_path).read_text()) if config_path else {}
    runs = []
    for module in ("m1_interest", "m2_carddemo"):
        sample = ROOT / "samples" / module
        manifest = json.loads((sample / "manifest.json").read_text())
        source = (sample / manifest["source"]).read_text()
        copybooks = files_in(sample / manifest["copybooks"])
        inputs = files_in(sample / manifest["inputs"])
        corpus_hash = freeze_corpus(inputs, destination / module / "shared-corpus")
        for configuration in ("B0", "twinrun", "twinrun-no-repair"):
            for seed in range(5):
                run_id = uuid.uuid4().hex
                folder = destination / module / configuration / str(seed) / run_id
                pipeline = Pipeline(Path(manifest["source"]).name, source, copybooks, inputs, folder,
                                    public_source=True, config={**config, "seed": seed},
                                    baseline=configuration == "B0", replay=replay, provenance=manifest)
                row = {"module": module, "config": configuration, "seed": seed, "run_id": run_id,
                       "corpus_sha256": corpus_hash, "run_dir": str(folder)}
                try:
                    result = pipeline.run(mutation=configuration != "B0", repair=configuration == "twinrun")
                    row.update(status="ok", parity=result["parity"],
                               parity_ratio=result["matched"] / result["total"] if result["total"] else None,
                               matched=result["matched"], total=result["total"])
                except Exception as exc:
                    # State contains the pipeline's redacted failure, not raw transport details.
                    state = json.loads((folder / "state.json").read_text())
                    row.update(status="failed", error=state.get("error", type(exc).__name__), parity_ratio=None)
                runs.append(row)
                write_json(destination / "runs.json", runs)
    summary = summarize_runs(runs)
    write_json(destination / "summary.json", summary)
    with (destination / "runs.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, sorted(set().union(*(row.keys() for row in runs))))
        writer.writeheader()
        writer.writerows(runs)
    table = ["# TwinRun measured evaluation", "",
             "All runs, including API failures, are retained in `runs.json` and their ledgers.",
             "Parity is on the frozen seed corpus only. Five fixed mutation seeds do not imply independent model samples:",
             "identical Gemini requests intentionally reuse the same response cache. B1 practitioner/manual timing is not fabricated.",
             "Equivalent mutants may survive; module-level parity does not identify a causal COBOL line by itself.", "",
             "| Module | Configuration | Runs | Failures | Best | Worst | Median |", "|---|---|---:|---:|---:|---:|---:|"]
    for row in summary:
        table.append("| " + " | ".join(str(row[key]) for key in ("module", "config", "runs", "failures", "best", "worst", "median")) + " |")
    (destination / "README.md").write_text("\n".join(table) + "\n")
    return {"runs": runs, "summary": summary}
