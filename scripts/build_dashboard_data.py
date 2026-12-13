"""Export recorded runs to static JSON for the dashboard (web/public/demo).

Usage: python scripts/build_dashboard_data.py
Reads eval/live*/runs.json plus the offline verify runs under out/dashboard-src
(made by `make dashboard-data`). Writes one file per run and an index.
"""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from twinrun.bundle import run_bundle  # noqa: E402

OUT = ROOT / "web/public/demo"
MODULES = {
    "m1_interest": {"title": "M1 · Interest batch", "summary": "Self-written batch with twelve planted hazards: packed decimals, truncation, separate signs, rounding, size errors, legacy dates."},
    "m2_carddemo": {"title": "M2 · AWS CardDemo CBCUS01C", "summary": "Real customer-file reader from AWS CardDemo, pinned commit. Uses BINARY and group REDEFINES. Recorded model runs predate analyzer support for these and fail closed; the offline reference candidate reaches parity on tested inputs."},
}
CONFIGS = {
    "B0": "One-shot translation by the model, judged by the harness. No repair.",
    "B1": "B0 plus the oracle-driven repair loop.",
    "twinrun": "Paragraph-by-paragraph translation onto cobol_rt, with repair.",
    "twinrun-no-repair": "TwinRun translation without the repair loop.",
}


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "runs").mkdir(parents=True)
    index = {"modules": {}, "runs": [], "configs": CONFIGS, "offline": []}
    for runs_file in sorted(ROOT.glob("eval/live*/runs.json")):
        for row in json.loads(runs_file.read_text()):
            module, config, seed = row["module"], row["config"], str(row["seed"])
            key = f"{module}.{config}.{seed}"
            folder = ROOT / row["run_dir"]
            if not folder.is_dir():
                print("missing", folder, file=sys.stderr)
                continue
            bundle = run_bundle(folder, label={"module": module, "config": config, "seed": seed, "kind": "live-eval",
                                               "evaluated": runs_file.parent.name})
            (OUT / "runs" / f"{key}.json").write_text(json.dumps(bundle, separators=(",", ":")))
            summary = {k: row.get(k) for k in ("status", "error", "parity", "parity_ratio", "matched", "total",
                                               "holdout_parity_ratio", "mutation_killed", "mutation_total", "mutation_score",
                                               "branch_coverage", "cobol_coverage", "repair_attempts",
                                               "functions_needing_inspection", "elapsed_seconds", "hazard_detection")}
            tokens = [(r.get("original_input_tokens", 0) or r.get("input_tokens", 0) or 0) +
                      (r.get("original_output_tokens", 0) or r.get("output_tokens", 0) or 0)
                      for r in bundle["ledger"] if r.get("prompt_hash")]
            summary["tokens"] = sum(tokens) or None
            summary["model_calls"] = len(tokens)
            summary["error"] = (summary.get("error") or "")[:400] or None
            index["runs"].append({"key": key, "module": module, "config": config, "seed": seed,
                                  "model": bundle["config"].get("model"), **summary})
            index["modules"].setdefault(module, {**MODULES.get(module, {"title": module}), "reference": key})
    # Offline verify runs: recorded candidates judged on seeds only vs the generated corpus.
    for folder in sorted((ROOT / "out/dashboard-src").glob("*")):
        meta = json.loads((folder / "dashboard.json").read_text())
        run = next(p.parent for p in folder.rglob("state.json"))
        key = f"offline.{folder.name}"
        bundle = run_bundle(run, label={**meta, "kind": "offline-verify"})
        (OUT / "runs" / f"{key}.json").write_text(json.dumps(bundle, separators=(",", ":")))
        result = bundle["result"] or {}
        index["offline"].append({"key": key, **meta, "status": bundle["status"], "parity": result.get("parity"),
                                 "matched": result.get("matched"), "total": result.get("total"),
                                 "splits": result.get("splits")})
    for module in index["modules"]:
        sample = ROOT / "samples" / module
        manifest = json.loads((sample / "manifest.json").read_text())
        hazards = sample / "planted-hazards.json"
        index["modules"][module].update({
            "seed_inputs": {p.name: p.read_text(errors="replace") for p in (sample / manifest["inputs"]).glob("*") if p.is_file()},
            "copybooks": {p.name: p.read_text(errors="replace") for p in (sample / manifest["copybooks"]).glob("*") if p.is_file()},
            "planted_hazards": json.loads(hazards.read_text())["hazards"] if hazards.exists() else [],
        })
    (OUT / "index.json").write_text(json.dumps(index, separators=(",", ":")))
    size = sum(p.stat().st_size for p in OUT.rglob("*.json"))
    print(f"wrote {len(index['runs'])} eval runs, {len(index['offline'])} offline runs, {size/1e6:.1f} MB to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
