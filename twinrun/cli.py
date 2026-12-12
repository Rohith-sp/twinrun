"""Command-line entry points; all execution shares the same bounded runner."""

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

from twinrun.engine import Pipeline, ROOT
from twinrun.gateway import KEY_VARIABLES


def load_env(path=None):
    """Read a local ignored .env; never overwrite explicitly exported values."""
    path = Path(path or ROOT / ".env")
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            name, value = line.removeprefix("export ").split("=", 1)
            if name.strip() in {*KEY_VARIABLES, "GEMINI_MODEL", "TWINRUN_PROVIDER", "TWINRUN_MODEL",
                                "TWINRUN_BASE_URL", "TWINRUN_FORCE_429", "TWINRUN_OUTPUT",
                                "TWINRUN_PRICE_INPUT_PER_M", "TWINRUN_PRICE_OUTPUT_PER_M", "TWINRUN_REVIEW_TOKEN"}:
                os.environ.setdefault(name.strip(), value.strip().strip("\"'"))


def files_in(directory):
    if not directory:
        return {}
    root = Path(directory)
    if not root.is_dir():
        raise ValueError(f"directory not found: {root}")
    return {p.name: p.read_bytes().decode("latin1") for p in sorted(root.iterdir()) if p.is_file()}


def format_summary(result, folder=None) -> str:
    """Human-readable verdict: splits, COBOL coverage, labels and first differences."""
    lines = [f"TwinRun verdict: {'PARITY' if result['parity'] else 'DIFFERENCES FOUND'} "
             f"({result['matched']}/{result['total']} records identical; parity on tested inputs only)"]
    for split, item in result.get("splits", {}).items():
        lines.append(f"  {split:8} {item['matched']}/{item['total']} {'ok' if item['parity'] else 'DIFFER'}")
    coverage = result.get("cobol_coverage")
    if coverage:
        lines.append(f"COBOL statement coverage (oracle): {coverage['covered']}/{coverage['total']}")
    attribution = result.get("attribution") or {}
    if attribution.get("fields"):
        lines.append(f"Differing fields: {', '.join(attribution['fields'])}")
        lines.append(f"  written by: {', '.join(attribution['direct']) or '-'}; "
                     f"upstream suspects: {', '.join(attribution['upstream']) or '-'}")
    lines.append("Functions:")
    for function in result.get("functions", []):
        cov = function.get("cobol_coverage") or {}
        detail = f"{cov.get('covered', '?')}/{cov.get('total', '?')} COBOL statements"
        lines.append(f"  {function['trust']:9} {function['name']:28} {detail}"
                     + (f"  [{function['attribution']}]" if function.get("attribution") else ""))
    diffs = (result.get("functions") or [{}])[0].get("diffs", [])
    for difference in diffs[:5]:
        fields = "; ".join(f"{f['field']}: COBOL {f['expected']!r} vs Python {f['actual']!r}"
                           for f in difference.get("fields", [])) or f"{difference.get('expected')!r} vs {difference.get('actual')!r}"
        lines.append(f"  {difference.get('split', 'train')} record {difference['record']}: {fields}")
    if len(diffs) > 5:
        lines.append(f"  ... {len(diffs) - 5} more differing records")
    if folder:
        lines.append(f"Evidence: {folder}")
    return "\n".join(lines)


def main(argv=None):
    load_env()
    parser = argparse.ArgumentParser(prog="twinrun", description="Parity on tested inputs; never proof of equivalence.")
    parser.add_argument("command", choices=["verify", "analyze", "gen-inputs", "translate", "diff", "mutate", "repair", "run", "baseline", "report", "review", "eval", "serve"])
    parser.add_argument("module", nargs="?")
    parser.add_argument("--copybooks")
    parser.add_argument("--inputs")
    parser.add_argument("--seed", help="seed input file (uses its basename)")
    parser.add_argument("--config")
    parser.add_argument("--run-dir")
    parser.add_argument("--output", default="out")
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--public-source", action="store_true")
    parser.add_argument("--translation-file", "--candidate", dest="translation_file",
                        help="Explicitly supplied Python; labelled user-supplied, not Gemini")
    parser.add_argument("--json", action="store_true", help="verify: print the full result as JSON")
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--no-mutation", action="store_true")
    parser.add_argument("--no-repair", action="store_true")
    parser.add_argument("--generate-inputs", action="store_true", help="(default) deterministic boundary corpus")
    parser.add_argument("--no-generate-inputs", action="store_true", help="use only the supplied seed records")
    parser.add_argument("--model-inputs", action="store_true", help="also ask Gemini for input records")
    parser.add_argument("--function")
    parser.add_argument("--decision", choices=["accept", "edit", "reject"])
    parser.add_argument("--reviewer")
    parser.add_argument("--reason", default="")
    parser.add_argument("--signoff", action="store_true")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--modules", default="m1_interest,m2_carddemo", help="eval: comma-separated sample names")
    parser.add_argument("--runs", type=int, default=5, help="eval: model samples per configuration")
    args = parser.parse_args(argv)
    try:
        if args.command == "serve":
            import uvicorn
            uvicorn.run("twinrun.api:app", host="127.0.0.1", port=args.port)
            return 0
        if args.command == "eval":
            from twinrun.evaluation import evaluate
            result = evaluate(Path(args.output), replay=args.replay, config_path=args.config,
                              modules=tuple(m for m in args.modules.split(",") if m), samples=args.runs)
            print(json.dumps(result, indent=2))
            return 1 if any(row["status"] == "failed" for row in result["runs"]) else 0
        if args.command in {"report", "review"}:
            if not (args.run_dir or args.module):
                raise ValueError("supply the existing run directory")
            folder = Path(args.run_dir or args.module)
            if args.command == "report":
                from twinrun.evidence import generate_report
                print(generate_report(folder))
            else:
                from twinrun.evidence import append_decision
                if args.decision == "edit":
                    raise ValueError("Use the review UI for edits; it reruns the complete corpus and mutation checks")
                print(json.dumps(append_decision(folder, args.function, args.decision, args.reviewer,
                                                 reason=args.reason, signoff=args.signoff)))
            return 0
        if not args.module:
            raise ValueError("module path is required")
        module = Path(args.module)
        config = json.loads(Path(args.config).read_text()) if args.config else {}
        config["max_repair_attempts"] = args.max_attempts
        inputs = files_in(args.inputs)
        if args.seed:
            seed = Path(args.seed)
            inputs[seed.name] = seed.read_bytes().decode("latin1")
        copybooks = files_in(args.copybooks)
        folder = Path(args.run_dir or Path(args.output) / module.stem / uuid.uuid4().hex)
        known_sample = module.resolve().is_relative_to((ROOT / "samples").resolve())
        pipeline = Pipeline(module.name, module.read_text(), copybooks, inputs, folder,
                            public_source=args.public_source or known_sample, config=config,
                            replay=args.replay, baseline=args.command == "baseline")
        translation = Path(args.translation_file).read_text() if args.translation_file else None
        if args.command == "verify":
            # The harness on its own: any candidate, no model, same checks as every pipeline run.
            if translation is None:
                raise ValueError("verify needs --candidate <python file>")
            result = pipeline.run(translation=translation, mutation=not args.no_mutation, repair=False,
                                  generate_inputs=not args.no_generate_inputs)
            print(json.dumps({"run_dir": str(folder), "result": result}, indent=2) if args.json
                  else format_summary(result, folder))
            return 0 if result["parity"] else 2
        if args.command in {"diff", "mutate", "repair"} and translation is None and (folder / "translation/program.py").exists():
            translation = (folder / "translation/program.py").read_text()
        result = pipeline.run(translation=translation,
                              mutation=not args.no_mutation,
                              repair=not args.no_repair and args.command != "baseline",
                              generate_inputs=not args.no_generate_inputs, model_inputs=args.model_inputs,
                              stop_after=args.command if args.command in {"analyze", "gen-inputs", "translate", "diff", "mutate"} else None)
        print(json.dumps({"run_dir": str(folder), "result": result}, indent=2))
        return 0
    except (ValueError, OSError, RuntimeError, SyntaxError) as exc:
        message = str(exc)
        for variable in KEY_VARIABLES:
            message = message.replace(os.getenv(variable) or "\0", "[REDACTED]")
        print(f"TwinRun: {message}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
