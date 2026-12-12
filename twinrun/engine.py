"""The application pipeline: model proposals, deterministic checks and evidence."""

import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

from twinrun.analyze import analyze
from twinrun.pipeline import dependency_order, freeze_corpus, safe_name, load_corpus
from twinrun.runner import Sandbox, compare_execution
from twinrun.mutation import mutants
from twinrun.translation import validate_module, validate_translation

ROOT = Path(__file__).resolve().parents[1]
TRANSLATION_SCHEMA = {
    "type": "object", "required": ["python", "source_lines", "assumptions"],
    "properties": {"python": {"type": "string"}, "source_lines": {"type": "array", "minItems": 2, "maxItems": 2, "items": {"type": "integer", "minimum": 1}},
                   "assumptions": {"type": "array", "items": {"type": "string"}}},
}


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, default=str) + "\n")
    temporary.replace(path)


def function_name(paragraph: str) -> str:
    name = paragraph.lower().replace("-", "_")
    # main() and initial_state() are the module entry surface; a COBOL
    # paragraph with the same spelling must not shadow them.
    return name + "_para" if name in {"main", "initial_state"} else name


def validate_file_widths(code: str, analysis: dict) -> None:
    """Reject a translated SequentialFile width that contradicts the copybooks."""
    expected = {f.get("assign", "").strip("\"'"): f.get("record_length")
                for f in analysis.get("files", []) if f.get("record_length")}
    for node in ast.walk(ast.parse(code)):
        if not isinstance(node, ast.Call) or len(node.args) < 2:
            continue
        func = node.func
        name = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
        if name != "SequentialFile":
            continue
        target, width = node.args[0], node.args[1]
        if (isinstance(target, ast.Constant) and isinstance(target.value, str)
                and isinstance(width, ast.Constant) and type(width.value) is int
                and target.value in expected and width.value != expected[target.value]):
            raise ValueError(f"SequentialFile {target.value} width {width.value} != {expected[target.value]}")


def coverage_for_function(code: str, name: str, coverage: dict) -> tuple[bool, float]:
    function = next((n for n in ast.walk(ast.parse(code)) if isinstance(n, ast.FunctionDef) and n.name == name), None)
    if function is None:
        return False, 0.0
    detail = next((item for path, item in coverage.get("files", {}).items() if path.endswith("program.py")), {})
    executed = {line for line in detail.get("executed_lines", []) if function.lineno < line <= function.end_lineno}
    branches = [pair for pair in detail.get("executed_branches", []) if function.lineno < pair[0] <= function.end_lineno]
    missing = [pair for pair in detail.get("missing_branches", []) if function.lineno < pair[0] <= function.end_lineno]
    return bool(executed), (len(branches) / (len(branches) + len(missing)) if branches or missing else float(bool(executed)))


class Pipeline:
    def __init__(self, name, source, copybooks, inputs, run_dir, *, public_source=False,
                 config=None, replay=False, gateway=None, baseline=False, provenance=None):
        from twinrun.ledger import Ledger
        if not public_source:
            raise ValueError("Confirm source is public, self-written or synthetic before processing")
        safe_name(name)
        self.name, self.source = name, source
        self.copybooks, self.inputs = dict(copybooks), dict(inputs)
        for filename in [*copybooks, *inputs]:
            safe_name(filename)
        if len(source.encode()) > 1_000_000 or sum(len(v.encode()) for v in [*copybooks.values(), *inputs.values()]) > 5_000_000:
            raise ValueError("source or supporting files exceed size limit")
        self.root = Path(run_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        defaults = json.loads((ROOT / "config/default.json").read_text())
        self.config = {**defaults, **(config or {})}
        self.config["model"] = self.config.get("model") or os.getenv("GEMINI_MODEL", "")
        # Rates are per million tokens; supply them locally so cost is never invented.
        for key, env in (("input_per_million", "TWINRUN_PRICE_INPUT_PER_M"), ("output_per_million", "TWINRUN_PRICE_OUTPUT_PER_M")):
            if os.getenv(env):
                self.config["pricing"] = {**self.config["pricing"], key: float(os.environ[env])}
        self.replay, self.baseline = replay, baseline
        self.gateway = gateway
        self.ledger = Ledger(self.root / "ledger.jsonl", self.root.name, name, {
            "name": "B0" if baseline else "twinrun",
            "settings_sha256": hashlib.sha256(json.dumps(self.config, sort_keys=True).encode()).hexdigest(),
        })
        self.sandbox = Sandbox(self.config["image"], self.config["timeout"])
        self.analysis, self.metadata, self.code, self.result = None, [], "", None
        self.stage = "queued"
        self.sample_provenance = provenance or {}
        self.state("queued")
        write_json(self.root / "config.json", self.config)

    def state(self, status="running", error=None):
        data = {"id": self.root.name, "status": status, "stage": self.stage, "replayed": self.replay}
        if error:
            data["error"] = error
        write_json(self.root / "state.json", data)

    def event(self, stage, **fields):
        self.stage = stage
        self.state()
        self.ledger.record(stage, **fields)

    def prepare(self):
        self.event("analyze", status="started")
        self.analysis = analyze(self.source, copybooks=self.copybooks)
        from twinrun.inputs import validate_records, line_mode
        for name, content in self.inputs.items():
            layout = self.analysis.get("input_layouts", {}).get(name)
            if layout:
                validate_records(content, layout, line_sequential=line_mode(self.analysis, name))
        write_json(self.root / "analysis.json", self.analysis)
        (self.root / "source.cbl").write_text(self.source)
        write_json(self.root / "request.json", {"name": self.name, "source": self.source,
                   "copybooks": self.copybooks, "inputs": self.inputs, "public_source": True})
        digest = freeze_corpus(self.inputs, self.root / "corpus")
        write_json(self.root / "provenance.json", {
            **self.sample_provenance, "module": self.name,
            "source_sha256": hashlib.sha256(self.source.encode()).hexdigest(),
            "copybooks": {name: hashlib.sha256(value.encode()).hexdigest() for name, value in self.copybooks.items()},
            "corpus_sha256": digest, "model_id": self.config["model"],
            "translation_origin": "not_generated", "replayed": self.replay,
            "claim": "Parity on tested inputs only; not equivalence or production certification.",
        })
        self.ledger.record("analyze", status="ok", unit=self.name)
        return self.analysis

    def get_gateway(self):
        from twinrun.gateway import GeminiGateway
        if self.gateway is None:
            self.gateway = GeminiGateway(
                os.getenv("GEMINI_API_KEY", ""), self.config["model"],
                attempts=self.config["max_attempts"], cache_dir=ROOT / ".cache/gemini",
                ledger=self.ledger, pricing=self.config["pricing"], replay=self.replay,
            )
        return self.gateway

    def ask(self, prompt, *, schema=TRANSLATION_SCHEMA, stage="translate", unit=""):
        return self.get_gateway().generate_json(
            prompt, schema=schema, replay=self.replay,
            generation_config=self.config["generation"], stage=stage, unit=unit)

    def generation_metadata(self, unit):
        if not self.ledger.path.exists():
            return {}
        rows = [json.loads(line) for line in self.ledger.path.read_text().splitlines() if line]
        row = next((event for event in reversed(rows) if event.get("unit") == unit and event.get("prompt_hash")), {})
        return {key: row.get(key) for key in ("model_id", "prompt_hash", "attempt")}

    def generate_inputs(self, use_model=True):
        """Validate proposed fixed-width text against seed widths before freezing."""
        self.event("gen_inputs", status="started")
        from twinrun.inputs import augment_inputs
        self.inputs = augment_inputs(self.inputs, self.analysis, self.ask if use_model else None,
                                     seed=self.config["seed"], ledger=self.ledger)
        digest = freeze_corpus(self.inputs, self.root / "corpus")
        provenance = json.loads((self.root / "provenance.json").read_text())
        provenance["corpus_sha256"] = digest
        write_json(self.root / "provenance.json", provenance)
        self.ledger.record("gen_inputs", status="ok")

    def translate(self):
        self.event("translate", status="started")
        if self.analysis["unsupported"] and not self.baseline:
            raise ValueError("Unsupported COBOL constructs: " + json.dumps(self.analysis["unsupported"]))
        if self.baseline:
            response = self.ask("Translate this COBOL batch program to a complete executable Python program. "
                                "Do not use cobol_rt. Preserve input/output filenames and bytes. Return JSON with python, source_lines, assumptions.\n"
                                + self.analysis.get("expanded_source", self.source), unit="B0")
            # B0 intentionally permits floats and ordinary arithmetic.
            if not isinstance(response.get("python"), str):
                raise ValueError("baseline missing Python")
            ast.parse(response["python"])
            self.code = response["python"]
            self.metadata = [{"name": p["name"], "source_lines": [p.get("start", p["line"]), p.get("end", p["line"])],
                              "assumptions": response.get("assumptions", []), "python": self.code}
                             for p in self.analysis["paragraphs"]]
        else:
            from cobol_rt import API_REFERENCE
            runtime_api = API_REFERENCE
            translated = {}
            file_meta = [{"assign": f["assign"].strip("\"'"), "organization": f.get("organization"),
                          "record": f.get("record"), "record_length": f.get("record_length")}
                         for f in self.analysis.get("files", [])]
            def translate_one(name, callees):
                paragraph = next(p for p in self.analysis["paragraphs"] if p["name"] == name)
                start, end = paragraph.get("start", paragraph["line"]), paragraph.get("end", paragraph["line"])
                error, response, parsed = "", None, None
                for _ in range(3):
                    prompt = (
                        f"Translate paragraph {name} to exactly one function named {function_name(name)}(state). "
                        "Use a shared dictionary state: state['COBOL-FIELD-NAME'] is its Decimal or text VALUE, not raw storage. "
                        "Use cobol_rt for ALL field numeric/record operations. Only COMP-3 values use packed codecs; DISPLAY numeric fields do NOT. "
                        "A field is COMP-3 only when its DATA entry says USAGE COMP-3; a leading S in the PIC does not make it packed. "
                        "Every numeric or edited receiver (for example PIC +999.99) must receive Decimal('0') or a numeric value, "
                        "never an empty string or spaces; spaces are only valid for PIC X text. "
                        "Write explicit MOVE assignments; never collapse several MOVEs into a loop or conditional expression. "
                        "`import cobol_rt` is already provided; never write 'from cobol_rt import cobol_rt'. "
                        "DISPLAY uses cobol_rt.display(value, pic), which includes the implied decimal point. "
                        "RecordCodec is for file records, NOT DISPLAY presentation. "
                        "Import Decimal for string constants; never float, round or direct arithmetic on fields. "
                        "Never use Python arithmetic operators (*,+,-,/,//,%,**) in expressions, even with Decimal operands. "
                        "Use cobol_rt.multiply/add/subtract/divide and move/compute explicitly instead. "
                        "Functions may call already translated callees with state. File handles may be kept in state. "
                        "Do not call functions at module scope. STOP RUN/GOBACK should set state['_stop']=True and return. "
                        "Return JSON python/source_lines/assumptions. Source lines must match the supplied range.\n"
                        f"source_lines MUST be exactly [{start}, {end}], not a list of individual lines.\n"
                        f"RANGE: {start}-{end}\nFULL SOURCE:\n{self.analysis.get('expanded_source', self.source)}\n"
                        f"DATA:\n{json.dumps(self.analysis.get('data', []))}\n"
                        f"FILES (use record_length exactly in SequentialFile):\n{json.dumps(file_meta)}\n"
                        f"RUNTIME API:\n{runtime_api}\nCALLEES:\n{json.dumps(callees)}"
                        + (f"\nPREVIOUS REJECTED: {error}" if error else ""))
                    try:
                        candidate = validate_translation(self.ask(prompt, unit=name))
                        if candidate["source_lines"] != [start, end]:
                            raise ValueError(f"source line range mismatch for {name}")
                        parsed = ast.parse(candidate["python"])
                        functions = [node.name for node in parsed.body if isinstance(node, ast.FunctionDef)]
                        if functions != [function_name(name)]:
                            raise ValueError(f"expected one function {function_name(name)}")
                        validate_file_widths(candidate["python"], self.analysis)
                    except ValueError as exc:
                        error = str(exc)
                        continue
                    response = candidate
                    break
                if response is None:
                    raise ValueError(f"translation rejected for {name}: {error}")
                return name, response

            # Paragraphs whose callees are all translated form a wave and run concurrently.
            callees_of = {p["name"]: set() for p in self.analysis["paragraphs"]}
            for call in self.analysis["calls"]:
                if call["to"] in callees_of:
                    callees_of[call["from"]].add(call["to"])
            pending = dependency_order(self.analysis)
            while pending:
                wave = [n for n in pending if callees_of[n] <= translated.keys()]
                if not wave:
                    raise ValueError("unresolvable paragraph dependencies")
                with ThreadPoolExecutor(max_workers=min(4, len(wave))) as pool:
                    futures = [pool.submit(translate_one, n, {c: translated[c] for c in sorted(callees_of[n])}) for n in wave]
                    outcomes = [f.result() for f in futures]
                for name, response in outcomes:
                    translated[name] = response["python"]
                    self.metadata.append({**response, **self.generation_metadata(name), "name": name})
                pending = [n for n in pending if n not in translated]
            entry = function_name(self.analysis["paragraphs"][0]["name"])
            bootstrap = None
            error = ""
            for _ in range(3):
                candidate = validate_translation(self.ask(
                    "Write only imports, initial_state(), and main() for the translated COBOL program. "
                    "main creates shared dictionary state initialized from DATA VALUE/defaults, then calls the translated "
                    f"entry paragraph function {entry}(state) exactly; implement PROCEDURE DIVISION paragraph fall-through "
                    "only by calling functions named in FUNCTIONS. Never invent a callee name. Stop when state['_stop'] is set. "
                    "Do not redefine translated functions. "
                    "state keys are uppercase COBOL field names, values are Decimal for numeric fields and strings for text. "
                    "Do NOT allocate raw WORKING-STORAGE bytes. "
                    "Use cobol_rt for numeric and record semantics. Preserve file names and record bytes. "
                    "`import cobol_rt` and Decimal are already provided; write Decimal('0') directly (cobol_rt.Decimal also exists). "
                    "Include if __name__ == '__main__': main(). Return JSON python/source_lines/assumptions.\n"
                    f"SOURCE:\n{self.analysis.get('expanded_source', self.source)}\n"
                    f"FUNCTIONS:\n{json.dumps(translated)}\nRUNTIME:\n{runtime_api}"
                    + (f"\nPREVIOUS REJECTED: {error}" if error else ""), unit="bootstrap"))
                code = ("from decimal import Decimal\nimport cobol_rt\n\n"
                        + "\n\n".join(translated.values()) + "\n\n" + candidate["python"])
                try:
                    validate_module(code)
                except ValueError as exc:
                    error = str(exc)
                    continue
                bootstrap = candidate
                break
            if bootstrap is None:
                raise ValueError(f"bootstrap translation rejected: {error}")
            self.code = code
        validate_module(self.code)
        self.save_translation("gemini")
        self.ledger.record("translate", status="ok")
        return self.code

    def save_translation(self, origin):
        # Canonical multiline formatting makes executable-line attribution unambiguous.
        self.code = ast.unparse(ast.parse(self.code)) + "\n"
        folder = self.root / "translation"
        folder.mkdir(exist_ok=True)
        (folder / "program.py").write_text(self.code)
        write_json(folder / "functions.json", self.metadata)
        provenance = json.loads((self.root / "provenance.json").read_text())
        provenance["translation_origin"] = origin
        provenance["translation_sha256"] = hashlib.sha256(self.code.encode()).hexdigest()
        write_json(self.root / "provenance.json", provenance)

    def stage_python(self, stage, code, frozen_inputs):
        for name, content in frozen_inputs.items():
            (stage / name).write_bytes(content.encode("latin1"))
        (stage / "program.py").write_text(code)
        shutil.copytree(ROOT / "cobol_rt", stage / "cobol_rt", ignore=shutil.ignore_patterns("__pycache__"))
        (stage / "twinrun").mkdir()
        (stage / "twinrun/__init__.py").write_text("")
        shutil.copy(ROOT / "twinrun/runtime.py", stage / "twinrun/runtime.py")

    def execute(self, code=None, oracle=None, coverage=True):
        frozen_inputs = load_corpus(self.root / "corpus")
        with tempfile.TemporaryDirectory(prefix="twinrun-") as td:
            stage = Path(td)
            stage.chmod(0o755)
            (stage / "module.cbl").write_text(self.analysis.get("expanded_source", self.source))
            for name, content in frozen_inputs.items():
                (stage / name).write_bytes(content.encode("latin1"))
            if oracle is None:
                oracle = self.sandbox.run(stage, ["sh", "-c", "cobc -x -o /work/.twinrun-oracle module.cbl && /work/.twinrun-oracle"])
            self.stage_python(stage, self.code if code is None else code, frozen_inputs)
            command = ["python", "-m", "coverage", "run", "--data-file=/work/.coverage", "--branch", "program.py"] if coverage else ["python", "program.py"]
            python = self.sandbox.run(stage, command)
        return self.finish_comparison(oracle, python)

    def finish_comparison(self, oracle, python):
        comparison = compare_execution(oracle, python)
        from twinrun.diff import compare_fields
        for file in self.analysis.get("files", []):
            name = file["assign"].strip("\"'")
            if file.get("layout") and name in comparison["outputs"]:
                comparison["outputs"][name] = compare_fields(
                    oracle["files"].get(name, "").encode("latin1"), python["files"].get(name, "").encode("latin1"),
                    file["layout"], record_width=file["record_length"] if file["organization"] == "SEQUENTIAL" else None)
        comparison["matched"] = sum(item["matched"] for item in comparison["outputs"].values())
        comparison["total"] = sum(item["total"] for item in comparison["outputs"].values())
        return oracle, python, comparison

    def diff(self):
        self.event("diff", status="started")
        oracle, python, comparison = self.execute()
        self.oracle, self.python, self.comparison = oracle, python, comparison
        write_json(self.root / "diff/oracle.json", oracle)
        write_json(self.root / "diff/python.json", python)
        write_json(self.root / "diff/diff.json", comparison)
        if oracle["status"] == "environment_error" or python["status"] == "environment_error":
            raise RuntimeError("Sandbox environment failure: " + (oracle["stderr"] or python["stderr"])[:2000])
        self.ledger.record("diff", status="ok" if comparison["parity"] else "failed",
                           error="" if comparison["parity"] else f"{oracle['status']}/{python['status']}")
        self.summarize([])
        return comparison

    def mutate(self):
        self.event("mutate", status="started")
        results = []
        items = list(mutants(self.code, self.config["max_mutants"], self.config["seed"]))
        oracle = getattr(self, "oracle", None) or self.execute()[0]
        frozen_inputs = load_corpus(self.root / "corpus")
        # One container runs every mutant, each in a fresh copy; the frozen-corpus oracle is reused.
        with tempfile.TemporaryDirectory(prefix="twinrun-mut-") as td:
            stage = Path(td)
            stage.chmod(0o755)
            jobs = []
            for index, item in enumerate(items):
                (stage / f"m{index}").mkdir()
                self.stage_python(stage / f"m{index}", item["python"], frozen_inputs)
                jobs.append({"dir": f"m{index}", "argv": ["python", "program.py"]})
            pythons = self.sandbox.run_many(stage, jobs) if jobs else []
        for item, python in zip(items, pythons):
            _, _, comparison = self.finish_comparison(oracle, python)
            # A mutant must break a previously passing result to be killed.
            if oracle["status"] != "ok" or python["status"] in {"environment_error", "output_limit"}:
                status = "invalid"
            else:
                status = "killed" if self.comparison["parity"] and not comparison["parity"] else "survived"
            result = {**item, "status": status, "python_status": python["status"]}
            results.append(result)
            (self.root / "mutation").mkdir(exist_ok=True)
            (self.root / f"mutation/{item['id']}.py").write_text(item["python"])
            self.ledger.record("mutate", unit=item["function"], status=status)
        write_json(self.root / "mutation/results.json", {
            "mutants": results, "killed": sum(m["status"] == "killed" for m in results), "total": len(results),
            "invalid": sum(m["status"] == "invalid" for m in results),
            "limits": "Equivalent mutants cannot be excluded automatically; survivors need human triage.",
        })
        self.summarize(results)
        return results

    def summarize(self, mutation_results):
        from twinrun.evidence import classify_function
        functions = []
        expanded = self.analysis.get("expanded_source", self.source).splitlines()
        all_differences = [dict(item, output=name) for name, output in self.comparison["outputs"].items()
                           for item in output["differences"]]
        for paragraph in self.analysis["paragraphs"]:
            name = paragraph["name"]
            pyname = function_name(name)
            metadata = next((m for m in self.metadata if m["name"] == name), {})
            start, end = paragraph.get("start", paragraph["line"]), paragraph.get("end", paragraph["line"])
            function = next((node for node in ast.walk(ast.parse(self.code)) if isinstance(node, ast.FunctionDef) and node.name == pyname), None)
            reached, branches = coverage_for_function(self.code, pyname, self.python.get("coverage", {}))
            own_mutants = [m for m in mutation_results if m["function"] == pyname]
            survivors = [m for m in own_mutants if m["status"] != "killed"]
            sensitive = any(h.get("kind", h.get("class")) in {"ROUNDED", "TRUNC", "SIZE_ERROR", "SIGN", "DATE", "FILE_STATUS"}
                            and (h.get("paragraph") == name or start <= h.get("line", 0) <= end)
                            for h in self.analysis["hazards"])
            unsupported = any(u.get("paragraph") is None or start <= u["line"] <= end for u in self.analysis["unsupported"])
            # Without mutation evidence we cannot award TESTED.
            trust = classify_function(self.comparison["parity"], reached, branches,
                                      len(survivors) if own_mutants else 1, unsupported=unsupported)
            functions.append({
                "id": pyname, "name": name, "source_lines": [start, end],
                "cobol": "\n".join(expanded[start-1:end]),
                "python": ast.get_source_segment(self.code, function) if function else metadata.get("python", self.code),
                "trust": trust, "sensitive": sensitive, "branch_coverage": branches,
                "parity": self.comparison["parity"], "reached": reached,
                "survivors": len(survivors) if own_mutants else 1, "unsupported": unsupported,
                "records": {"total": self.comparison["total"], "matched": self.comparison["matched"],
                            "mismatched": self.comparison["total"] - self.comparison["matched"]},
                "record_attribution": "Whole-module corpus counts; per-record function tracing is not inferred.",
                "mutants": {"killed": len(own_mutants)-len(survivors), "total": len(own_mutants), "survivors": survivors},
                "diffs": all_differences, "assumptions": metadata.get("assumptions", []),
                "explanation": metadata.get("explanation", f"Translated from COBOL lines {start}–{end}; inspect assumptions and execution evidence."),
                "model_id": self.config["model"], "prompt_hash": metadata.get("prompt_hash", ""),
            })
        self.result = {**self.comparison, "functions": functions, "replayed": self.replay,
                       "claim": "Parity on tested inputs; not proof of equivalence.",
                       "baseline": self.baseline}
        write_json(self.root / "result.json", self.result)
        return self.result

    def repair(self, max_attempts=None):
        self.event("repair", status="started")
        attempts = max_attempts if max_attempts is not None else self.config["max_repair_attempts"]
        for attempt in range(attempts):
            if self.comparison["parity"]:
                break
            response = self.ask("Repair this complete Python translation using failing execution evidence. "
                                "Use cobol_rt. Return JSON python/source_lines/assumptions; preserve paragraph function names. "
                                "Do not invent passing results.\nSOURCE:\n" + self.source + "\nPYTHON:\n" + self.code
                                + "\nDIFF:\n" + json.dumps(self.comparison)
                                + "\nERROR:\n" + self.python["stderr"], stage="repair", unit=f"attempt-{attempt+1}")
            proposal = validate_translation(response)["python"]
            oracle, python, comparison = self.execute(proposal)
            previous_bad = {(name, d["record"]) for name, output in self.comparison["outputs"].items() for d in output["differences"]}
            new_bad = {(name, d["record"]) for name, output in comparison["outputs"].items() for d in output["differences"]}
            accept = python["status"] == "ok" and new_bad <= previous_bad and (comparison["parity"] or len(new_bad) < len(previous_bad))
            self.ledger.record("repair", attempt=attempt+1, status="ok" if accept else "rejected")
            if accept:
                self.code, self.oracle, self.python, self.comparison = proposal, oracle, python, comparison
                self.save_translation("gemini-repaired")
                self.diff()
                self.mutate()
        return self.result

    def report(self):
        from twinrun.evidence import generate_report
        self.event("report", status="started")
        self.ledger.export_csv(self.root / "ledger.csv")
        report = generate_report(self.root)
        self.ledger.record("report", status="ok")
        self.ledger.export_csv(self.root / "ledger.csv")
        return report

    def run(self, *, mutation=True, repair=True, generate_inputs=False, translation=None, stop_after=None):
        started = time.monotonic()
        try:
            self.prepare()
            if stop_after == "analyze":
                self.state("completed")
                return self.analysis
            if generate_inputs or stop_after == "gen-inputs":
                self.generate_inputs(use_model=(self.replay or bool(os.getenv("GEMINI_API_KEY"))) and not self.baseline)
            if stop_after == "gen-inputs":
                self.state("completed")
                return {"corpus": str(self.root / "corpus")}
            if translation is not None:
                ast.parse(translation)
                self.code = translation
                self.metadata = [{"name": p["name"], "assumptions": ["User-supplied translation, not Gemini output."]} for p in self.analysis["paragraphs"]]
                self.save_translation("user-supplied")
            else:
                self.translate()
            if stop_after == "translate":
                self.state("completed")
                return {"translation": str(self.root / "translation/program.py")}
            self.diff()
            if mutation and stop_after != "diff":
                self.mutate()
            if repair and translation is None and not self.baseline and stop_after not in {"diff", "mutate"}:
                self.repair()
            self.report()
            self.state("completed")
            self.ledger.record("run", status="ok", latency_ms=(time.monotonic()-started)*1000)
            self.ledger.export_csv(self.root / "ledger.csv")
            return self.result
        except Exception as exc:
            # Do not persist request URLs, headers or arbitrary exception text containing credentials.
            message = str(exc).replace(os.getenv("GEMINI_API_KEY") or "\0", "[REDACTED]")
            self.ledger.record(self.stage, status="failed", error=message[:2000])
            self.state("failed", message[:2000])
            self.ledger.export_csv(self.root / "ledger.csv")
            raise
