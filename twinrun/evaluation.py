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


def hazard_detection(analysis, planted, source_map=None):
    """Precision/recall against a sample's planted hazard sites.

    Planted samples use unexpanded source coordinates; analysis hazards use
    expanded-source lines. ``source_map`` translates between them.
    """
    detected = analysis.get("hazards", [])
    expected = planted.get("hazards", []) if planted else []
    expanded = {}
    if source_map:
        for index, origin in enumerate(source_map, start=1):
            if origin.get("file") == "<source>":
                expanded.setdefault(origin.get("line"), []).append(index)

    def candidate_lines(item):
        if expanded:
            start, end = item.get("line_start"), item.get("line_end")
            return [line for origin in range(start, end + 1) for line in expanded.get(origin, [])]
        return list(range(item.get("line_start", item.get("line")), item.get("line_end", item.get("line_start", item.get("line"))) + 1))

    def matched(item):
        lines = candidate_lines(item)
        return any(h.get("kind", h.get("class")) == item.get("class") and h.get("line") in lines
                   for h in detected)

    hits = sum(1 for item in expected if matched(item))
    return {"planted": len(expected), "detected": len(detected), "matched": hits,
            "recall": hits / len(expected) if expected else None,
            "precision": hits / len(detected) if detected else None}


def _timestamp(row):
    from datetime import datetime
    try:
        return datetime.fromisoformat(row["timestamp"])
    except (KeyError, TypeError, ValueError):
        return None


def run_metrics(result, coverage, ledger_rows):
    """Extract measured PRD metrics from one retained run."""
    functions = result.get("functions", [])
    killed = sum(f.get("mutants", {}).get("killed", 0) for f in functions)
    total = sum(f.get("mutants", {}).get("total", 0) for f in functions)
    detail = next((v for k, v in coverage.get("files", {}).items() if k.endswith("program.py")), {})
    executed = len(detail.get("executed_branches", []))
    missing = len(detail.get("missing_branches", []))
    repairs = sum(1 for row in ledger_rows
                  if row.get("stage") == "repair" and row.get("status") in {"ok", "rejected"})
    edits = sum(1 for row in ledger_rows
                if row.get("decision") == "edit"
                or (row.get("stage") == "review" and row.get("status") == "edit"))
    tokens = sum((row.get("input_tokens") or 0) + (row.get("output_tokens") or 0) for row in ledger_rows)
    priced = [row["cost_usd"] for row in ledger_rows if row.get("cost_usd") is not None]
    times = [stamp for row in ledger_rows if (stamp := _timestamp(row))]
    return {
        "mutation_killed": killed, "mutation_total": total,
        "mutation_score": killed / total if total else None,
        "branch_coverage": executed / (executed + missing) if executed + missing else None,
        "cobol_coverage": (result.get("cobol_coverage") or {}).get("ratio"),
        "holdout_parity_ratio": (lambda h: h["matched"] / h["total"] if h and h.get("total") else None)(
            (result.get("splits") or {}).get("holdout")),
        "repair_attempts": repairs, "manual_edits": edits,
        "functions_needing_inspection": sum(1 for f in functions
                                            if f.get("trust") != "TESTED" or f.get("sensitive")),
        "tokens": tokens, "cost_usd": sum(priced) if priced else None,
        "cost_unknown_events": sum(1 for row in ledger_rows
                                   if "input_tokens" in row and row.get("cost_usd") is None),
        "elapsed_seconds": (max(times) - min(times)).total_seconds() if times else None,
    }


def _run_folder_metrics(folder: Path, result: dict, ledger_rows: list, analysis: dict, planted):
    coverage = {}
    python_path = folder / "diff" / "python.json"
    if python_path.exists():
        coverage = json.loads(python_path.read_text()).get("coverage") or {}
    metrics = run_metrics(result, coverage, ledger_rows)
    if planted:
        metrics["hazard_detection"] = hazard_detection(analysis, planted, analysis.get("source_map"))
    breakdown = {}
    for function in result.get("functions", []):
        mismatched = function.get("records", {}).get("mismatched", 0)
        if not mismatched:
            continue
        for hazard in analysis.get("hazards", []):
            same = hazard.get("paragraph") == function.get("name")
            in_range = function.get("source_lines", [0, -1])[0] <= hazard.get("line", 0) <= function.get("source_lines", [0, -1])[1]
            if same or in_range:
                kind = hazard.get("kind", hazard.get("class"))
                breakdown[kind] = breakdown.get(kind, 0) + mismatched
    metrics["divergences_by_hazard_coarse"] = breakdown
    return metrics


def summarize_runs(runs):
    groups = defaultdict(list)
    for row in runs:
        groups[(row["module"], row["config"])].append(row)
    result = []
    for (module, config), rows in sorted(groups.items()):
        values = [row["parity_ratio"] for row in rows if row.get("parity_ratio") is not None]
        def mean(key):
            items = [row[key] for row in rows if row.get(key) is not None]
            return statistics.mean(items) if items else None
        def total(key):
            return sum(row.get(key) or 0 for row in rows)
        result.append({"module": module, "config": config, "runs": len(rows),
                       "failures": sum(row["status"] == "failed" for row in rows),
                       "best": max(values) if values else None, "worst": min(values) if values else None,
                       "median": statistics.median(values) if values else None,
                       "mean_mutation_score": mean("mutation_score"),
                       "mean_branch_coverage": mean("branch_coverage"),
                       "mean_cobol_coverage": mean("cobol_coverage"),
                       "mean_holdout_parity": mean("holdout_parity_ratio"),
                       "total_tokens": total("tokens"), "total_cost_usd": total("cost_usd"),
                       "total_repair_attempts": total("repair_attempts"),
                       "total_manual_edits": total("manual_edits"),
                       "total_inspected_functions": total("functions_needing_inspection"),
                       "total_elapsed_seconds": total("elapsed_seconds")})
    return result


CONFIGURATIONS = ("B0", "B1", "twinrun", "twinrun-no-repair")
DEFAULT_CONFIG = json.loads((ROOT / "config/default.json").read_text())


def shared_corpus(manifest, source, copybooks, inputs, folder, config):
    """Build the generated corpus once per module, so every configuration and
    seed is judged on byte-identical training and held-out records."""
    builder = Pipeline(Path(manifest["source"]).name, source, copybooks, inputs, folder,
                       public_source=True, config=config, provenance=manifest)
    try:
        builder.prepare()
        builder.generate_inputs(use_model=False)
    except ValueError:
        # Analysis failures (e.g. unsupported constructs) surface again in each run.
        return inputs, {}
    return builder.inputs, builder.holdout


def evaluate(destination: Path, *, replay=False, config_path=None, modules=("m1_interest", "m2_carddemo"), samples=5):
    destination.mkdir(parents=True, exist_ok=True)
    config = json.loads(Path(config_path).read_text()) if config_path else {}
    runs = []
    quota_spent = False
    for module in modules:
        sample = ROOT / "samples" / module
        manifest = json.loads((sample / "manifest.json").read_text())
        source = (sample / manifest["source"]).read_text()
        copybooks = files_in(sample / manifest["copybooks"])
        inputs = files_in(sample / manifest["inputs"])
        inputs, holdout = shared_corpus(manifest, source, copybooks, inputs, destination / module / "corpus-build", config)
        corpus_hash = freeze_corpus(inputs, destination / module / "shared-corpus")
        if holdout:
            freeze_corpus(holdout, destination / module / "shared-holdout")
        sampling = {**DEFAULT_CONFIG.get("eval_sampling", {}), **config.get("eval_sampling", {})}
        # B0: one-shot Gemini, no runtime, no loop. B1: B0 plus the same oracle-driven
        # repair loop. B0 -> B1 -> twinrun separates the loop's effect from cobol_rt's.
        for configuration in CONFIGURATIONS:
            for seed in range(samples):
                run_id = uuid.uuid4().hex
                folder = destination / module / configuration / str(seed) / run_id
                # Seed and temperature enter the request (and so the cache key):
                # five runs are five model samples, not one cached reply replayed.
                generation = {**DEFAULT_CONFIG["generation"], **config.get("generation", {}), **sampling, "seed": seed}
                pipeline = Pipeline(Path(manifest["source"]).name, source, copybooks, inputs, folder,
                                    public_source=True, config={**config, "seed": seed, "generation": generation},
                                    baseline=configuration in {"B0", "B1"}, replay=replay, provenance=manifest,
                                    holdout=holdout, label=configuration)
                row = {"module": module, "config": configuration, "seed": seed, "run_id": run_id,
                       "corpus_sha256": corpus_hash, "run_dir": str(folder)}
                result = {}
                if quota_spent:
                    # Every further live call would fail; keep the row so nothing is hidden.
                    row.update(status="skipped", error="daily Gemini quota exhausted earlier in this evaluation",
                               parity_ratio=None)
                    runs.append(row)
                    write_json(destination / "runs.json", runs)
                    continue
                try:
                    result = pipeline.run(mutation=configuration not in {"B0", "B1"},
                                          repair=configuration in {"B1", "twinrun"}, generate_inputs=False)
                    row.update(status="ok", parity=result["parity"],
                               parity_ratio=result["matched"] / result["total"] if result["total"] else None,
                               matched=result["matched"], total=result["total"])
                except Exception as exc:
                    # State contains the pipeline's redacted failure, not raw transport details.
                    state = json.loads((folder / "state.json").read_text())
                    row.update(status="failed", error=state.get("error", type(exc).__name__), parity_ratio=None)
                    quota_spent = quota_spent or "daily quota" in str(row["error"])
                analysis_path = folder / "analysis.json"
                ledger_path = folder / "ledger.jsonl"
                if analysis_path.exists():
                    analysis = json.loads(analysis_path.read_text())
                    ledger_rows = ([json.loads(line) for line in ledger_path.read_text().splitlines() if line]
                                   if ledger_path.exists() else [])
                    planted_path = sample / "planted-hazards.json"
                    planted = json.loads(planted_path.read_text()) if planted_path.exists() else None
                    row.update(_run_folder_metrics(folder, result, ledger_rows, analysis, planted))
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
             "Parity is on the frozen corpus only: seed records plus deterministic layout-generated records, with every",
             "fourth generated record held out from repair. All configurations and seeds share the same corpus.",
             "Each seed is sent to Gemini with the configured sampling temperature, so runs are separate model samples.",
             "H1 practitioner/manual timing is not fabricated.",
             "Equivalent mutants may survive; module-level parity does not identify a causal COBOL line by itself.", "",
             "| Module | Configuration | Runs | Failures | Best | Worst | Median |", "|---|---|---:|---:|---:|---:|---:|"]
    for row in summary:
        table.append("| " + " | ".join(str(row[key]) for key in ("module", "config", "runs", "failures", "best", "worst", "median")) + " |")
    table += ["", "| Module | Config | Held-out parity | COBOL coverage | Mutation | Tokens | Cost USD | Repairs | Manual edits | Functions inspected | Elapsed s |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for row in summary:
        def fmt(value):
            return "n/a" if value is None else f"{value:.3f}" if isinstance(value, float) else str(value)
        table.append("| " + " | ".join(fmt(row[key]) for key in
            ("module", "config", "mean_holdout_parity", "mean_cobol_coverage", "mean_mutation_score", "total_tokens",
             "total_cost_usd", "total_repair_attempts", "total_manual_edits",
             "total_inspected_functions", "total_elapsed_seconds")) + " |")
    table += ["", "Hazard detection is reported per run in `runs.json` against each sample's planted hazards.",
              "Planted lists name key sites, not every hazard the analyzer may legitimately flag, so",
              "precision is a lower bound and recall is the primary measure. `source_map` translates",
              "unexpanded planted coordinates to expanded analysis lines.",
              "`divergences_by_hazard_coarse` counts mismatched records against every hazard present in the",
              "failing function; it is an upper bound, not causal attribution.",
              "Identical cached model requests record zero tokens and cost; use a cold run for operational",
              "usage. Cost is `n/a` when no price is configured even though tokens were spent."]
    (destination / "README.md").write_text("\n".join(table) + "\n")
    return {"runs": runs, "summary": summary}
