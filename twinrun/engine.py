"""The application pipeline: model proposals, deterministic checks and evidence."""

import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path

from twinrun.analyze import analyze
from twinrun.gateway import KEY_VARIABLES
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


def runtime_reference(analysis: dict) -> str:
    """API text for the prompt; helpers only some programs need are added on demand so
    other programs keep their exact prompt (and replay-cache identity)."""
    from cobol_rt import API_REFERENCE, BINARY_API_NOTE, NUMERIC_API_NOTE, REFMOD_API_NOTE
    sources = [node.get("source", "") for node in analysis.get("ast", [])]
    notes = []
    if any(re.search(r"\b(?:NOT\s+)?NUMERIC\b", source, re.I) for source in sources):
        notes.append(NUMERIC_API_NOTE)
    if any(re.search(r"\w\s*\(\s*\d+\s*:", source) for source in sources):
        notes.append(REFMOD_API_NOTE)
    if any(item.get("overlay_bytes") for item in analysis.get("data", [])):
        notes.append(BINARY_API_NOTE)
    return "\n".join([API_REFERENCE, *notes])


def function_name(paragraph: str) -> str:
    name = paragraph.lower().replace("-", "_")
    if name[0].isdigit():  # COBOL allows 1000-INIT; a Python identifier cannot start with a digit
        name = "p_" + name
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
                 config=None, replay=False, gateway=None, baseline=False, provenance=None,
                 holdout=None, label=None, llm=None):
        from twinrun.ledger import Ledger
        if not public_source:
            raise ValueError("Confirm source is public, self-written or synthetic before processing")
        safe_name(name)
        self.name, self.source = name, source
        self.copybooks, self.inputs = dict(copybooks), dict(inputs)
        # Held-out records never reach the repair prompt; they only judge the result.
        self.holdout = dict(holdout or {})
        for filename in [*copybooks, *inputs, *self.holdout]:
            safe_name(filename)
        if len(source.encode()) > 1_000_000 or sum(len(v.encode()) for v in [*copybooks.values(), *inputs.values(), *self.holdout.values()]) > 5_000_000:
            raise ValueError("source or supporting files exceed size limit")
        self.root = Path(run_dir)
        self.root.mkdir(parents=True, exist_ok=True)
        defaults = json.loads((ROOT / "config/default.json").read_text())
        self.config = {**defaults, **(config or {})}
        from twinrun.gateway import provider_settings
        self.provider, self.base_url, self.key_variable, env_model = provider_settings()
        self.config["model"] = self.config.get("model") or env_model
        # Per-run credentials (bring your own key) override the environment.
        # The key lives only on this object: it is never written to config,
        # request, ledger or state files.
        self._api_key = None
        if llm:
            from twinrun.gateway import PROVIDERS
            provider = (llm.get("provider") or self.provider).strip().lower()
            if provider not in PROVIDERS:
                raise ValueError(f"unknown provider {provider!r}")
            if provider != self.provider:
                self.base_url = PROVIDERS[provider][0] or ""
            self.provider = provider
            self.base_url = (llm.get("base_url") or self.base_url or "").rstrip("/")
            if provider not in {"gemini", "anthropic"} and not self.base_url:
                raise ValueError("A base URL is required for the openai-compatible provider")
            self.config["model"] = (llm.get("model") or "").strip() or self.config["model"]
            self._api_key = llm.get("api_key") or None
        self.config["provider"] = self.provider
        # Rates are per million tokens; supply them locally so cost is never invented.
        for key, env in (("input_per_million", "TWINRUN_PRICE_INPUT_PER_M"), ("output_per_million", "TWINRUN_PRICE_OUTPUT_PER_M")):
            if os.getenv(env):
                self.config["pricing"] = {**self.config["pricing"], key: float(os.environ[env])}
        self.replay, self.baseline = replay, baseline
        self.gateway = gateway
        self.ledger = Ledger(self.root / "ledger.jsonl", self.root.name, name, {
            "name": label or ("B0" if baseline else "twinrun"),
            "settings_sha256": hashlib.sha256(json.dumps(self.config, sort_keys=True).encode()).hexdigest(),
        })
        self.sandbox = Sandbox(self.config["image"], self.config["timeout"])
        self.analysis, self.metadata, self.code, self.result = None, [], "", None
        self.oracles, self.holdout_comparison, self.holdout_python = {}, None, None
        self.mutation_enabled = True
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
        digest = self.freeze()
        write_json(self.root / "provenance.json", {
            **self.sample_provenance, "module": self.name,
            "source_sha256": hashlib.sha256(self.source.encode()).hexdigest(),
            "copybooks": {name: hashlib.sha256(value.encode()).hexdigest() for name, value in self.copybooks.items()},
            "corpus_sha256": digest, "holdout_sha256": self.holdout_digest, "model_id": self.config["model"],
            "translation_origin": "not_generated", "replayed": self.replay,
            "claim": "Parity on tested inputs only; not equivalence or production certification.",
        })
        self.ledger.record("analyze", status="ok", unit=self.name)
        return self.analysis

    def freeze(self):
        """Freeze the training corpus and, if present, the held-out corpus."""
        self.oracles = {}
        digest = freeze_corpus(self.inputs, self.root / "corpus")
        self.holdout_digest = freeze_corpus(self.holdout, self.root / "holdout") if self.holdout else None
        return digest

    def get_gateway(self):
        from twinrun.gateway import GeminiGateway
        if self.gateway is None:
            self.gateway = GeminiGateway(
                self._api_key or os.getenv(self.key_variable, ""), self.config["model"],
                provider=self.provider, base_url=self.base_url,
                attempts=self.config["max_attempts"], cache_dir=ROOT / ".cache/gemini",
                ledger=self.ledger, pricing=self.config["pricing"], replay=self.replay,
                timeout=self.config.get("request_timeout", 180),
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

    def generate_inputs(self, use_model=False):
        """Extend the seed corpus with deterministic layout-driven records.

        Every fourth generated record is held out: repair never sees it, and the
        final verdict includes it. Model proposals (optional) join the training split.
        """
        self.event("gen_inputs", status="started")
        from twinrun.corpus import generate_records, split_holdout
        from twinrun.inputs import line_mode, validate_records
        inputs = dict(self.inputs)
        layouts = self.analysis.get("input_layouts", {})
        holdout, generated_any = {}, False
        for name, content in inputs.items():
            layout = layouts.get(name)
            holdout[name] = content
            if not layout:
                self.ledger.record("gen_inputs", unit=name, status="skipped",
                                   error="No resolved input layout; seed preserved without generation")
                continue
            line_sequential = line_mode(self.analysis, name)
            seeds = validate_records(content, layout, line_sequential=line_sequential)
            try:
                generated = generate_records(layout, seeds, self.analysis, seed=self.config["seed"],
                                             limit=self.config.get("max_generated_records", 400))
            except ValueError as exc:
                self.ledger.record("gen_inputs", unit=name, status="skipped", error=f"layout not generatable: {exc}")
                continue
            train, held = split_holdout(generated)
            join = (lambda rows: "".join(r + "\n" for r in rows)) if line_sequential else "".join
            inputs[name], holdout[name] = join(seeds + train), join(held)
            generated_any = generated_any or bool(held)
            self.ledger.record("gen_inputs", unit=name, status="ok", records=len(seeds) + len(train),
                               holdout_records=len(held), generator="deterministic-boundary-v1")
        self.inputs = inputs
        self.holdout = holdout if generated_any else {}
        self.freeze()
        if use_model:
            for _ in range(self.config.get("model_input_rounds", 1)):
                if not self.coverage_guided_inputs():
                    break
        digest = self.freeze()
        provenance = json.loads((self.root / "provenance.json").read_text())
        provenance["corpus_sha256"], provenance["holdout_sha256"] = digest, self.holdout_digest
        write_json(self.root / "provenance.json", provenance)
        self.ledger.record("gen_inputs", status="ok")

    def coverage_guided_inputs(self) -> int:
        """Ask Gemini for records that reach COBOL statements the corpus never executes.

        Coverage comes from the oracle, so this step needs no translation. Proposals
        are validated against the layout; only records that raise oracle coverage
        are kept, split between training and held-out like generated records.
        Returns the number of records kept.
        """
        from twinrun.corpus import split_holdout
        from twinrun.coverage import cobol_coverage, merge_hits
        from twinrun.inputs import line_mode, validate_records
        before = cobol_coverage(self.analysis, merge_hits(self.run_oracle("train").get("trace")))
        uncovered = [dict(item, paragraph=name) for name, paragraph in before["paragraphs"].items()
                     for item in paragraph["uncovered"]]
        if not uncovered:
            self.ledger.record("gen_inputs", unit="coverage", status="skipped", error="every statement already executed")
            return 0
        kept_total = 0
        for name, layout in self.analysis.get("input_layouts", {}).items():
            if name not in self.inputs:
                continue
            line_sequential = line_mode(self.analysis, name)
            current = validate_records(self.inputs[name], layout, line_sequential=line_sequential)
            response = self.ask(
                "The COBOL batch program below never executes the listed statements on the current input records. "
                f"Propose fixed-width records for input file {name} that make each statement execute. "
                "Every record must match the layout exactly (offsets, lengths, digits only in numeric fields). "
                "Statements that only run on I/O failures cannot be reached by data; skip them. "
                "Return JSON {\"records\": [string, ...]} with at most 20 records.\n"
                f"UNEXECUTED STATEMENTS:\n{json.dumps(uncovered[:40])}\n"
                f"LAYOUT:\n{json.dumps(layout)}\nEXAMPLE RECORDS:\n{json.dumps(current[:5])}\n"
                f"SOURCE (COPY expanded):\n{self.analysis.get('expanded_source', self.source)}",
                schema={"type": "object", "required": ["records"], "properties": {
                    "records": {"type": "array", "items": {"type": "string"}, "maxItems": 20}}},
                stage="gen_inputs", unit=f"coverage:{name}")
            proposals, invalid = [], 0
            for record in response.get("records", []):
                try:
                    if len(validate_records(record + ("\n" if line_sequential else ""), layout,
                                            line_sequential=line_sequential)) != 1:
                        raise ValueError("one record expected")
                except (ValueError, UnicodeError):
                    invalid += 1
                    continue
                if record not in current and record not in proposals:
                    proposals.append(record)
            if not proposals:
                self.ledger.record("gen_inputs", unit=f"coverage:{name}", status="ok", records=0, invalid_records=invalid)
                continue
            # Without an existing held-out corpus (no generatable layout) everything trains.
            train, held = split_holdout(proposals) if name in self.holdout else (proposals, [])
            join = (lambda rows: "".join(r + "\n" for r in rows)) if line_sequential else "".join
            previous = (dict(self.inputs), dict(self.holdout))
            self.inputs[name] = self.inputs[name] + join(train)
            if held:
                self.holdout[name] = self.holdout[name] + join(held)
            self.freeze()
            after = cobol_coverage(self.analysis, merge_hits(self.run_oracle("train").get("trace")))
            if after["covered"] <= before["covered"]:
                # No new statement reached: keep the corpus lean and the evidence honest.
                self.inputs, self.holdout = previous
                self.freeze()
                self.ledger.record("gen_inputs", unit=f"coverage:{name}", status="ok", records=0,
                                   invalid_records=invalid, rejected_no_gain=len(proposals))
                continue
            kept_total += len(proposals)
            self.ledger.record("gen_inputs", unit=f"coverage:{name}", status="ok", records=len(proposals),
                               invalid_records=invalid, coverage_before=before["covered"],
                               coverage_after=after["covered"], statements=before["total"])
            before = after
        return kept_total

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
            runtime_api = runtime_reference(self.analysis)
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
                        "Never apply Python arithmetic operators to COBOL field values or Decimals, even via a local variable; "
                        "use cobol_rt.multiply/add/subtract/divide and move/compute instead. Plain integer loop counters and "
                        "table indices (for example i + 1 with i from range()) may use + - * // %. "
                        "Prefer readable Python control flow (for/while, early return) over emulating COBOL jumps. "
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

    def _stage(self, folder: Path, split: str):
        corpus = self.root / ("corpus" if split == "train" else "holdout")
        for name, content in load_corpus(corpus).items():
            (folder / name).write_bytes(content.encode("latin1"))

    def run_oracle(self, split="train"):
        """Compile the ORIGINAL source with its copybooks and run it, traced.

        The oracle is not the analyzer's COPY expansion, so an expander defect
        cannot make both sides agree. Results are cached per frozen corpus, so
        diff, repair and every mutant reuse one oracle run.
        """
        if split not in self.oracles:
            with tempfile.TemporaryDirectory(prefix="twinrun-") as td:
                stage = Path(td)
                stage.chmod(0o755)
                self._stage(stage, split)
                (stage / "module.cbl").write_text(self.source)
                books = stage / "copybooks"
                books.mkdir()
                for name, text in self.copybooks.items():
                    (books / name).write_text(text)
                self.oracles[split] = self.sandbox.run(stage, ["sh", "-c",
                    "cobc -x -ftraceall -I copybooks -o /work/.twinrun-oracle module.cbl && /work/.twinrun-oracle"],
                    trace=True)
        return self.oracles[split]

    def stage_python(self, stage, code, split="train"):
        self._stage(stage, split)
        (stage / "program.py").write_text(code)
        shutil.copytree(ROOT / "cobol_rt", stage / "cobol_rt", ignore=shutil.ignore_patterns("__pycache__"))
        (stage / "twinrun").mkdir()
        (stage / "twinrun/__init__.py").write_text("")
        shutil.copy(ROOT / "twinrun/runtime.py", stage / "twinrun/runtime.py")

    def execute(self, code=None, split="train", coverage=True):
        oracle = self.run_oracle(split)
        with tempfile.TemporaryDirectory(prefix="twinrun-") as td:
            stage = Path(td)
            stage.chmod(0o755)
            self.stage_python(stage, self.code if code is None else code, split)
            command = (["python", "-m", "coverage", "run", "--data-file=/work/.coverage", "--branch", "program.py"]
                       if coverage else ["python", "program.py"])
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
        self.holdout_comparison = None
        if self.holdout:
            held_oracle, self.holdout_python, self.holdout_comparison = self.execute(split="holdout")
            write_json(self.root / "diff/holdout_oracle.json", held_oracle)
            write_json(self.root / "diff/holdout_python.json", self.holdout_python)
            write_json(self.root / "diff/holdout.json", self.holdout_comparison)
            self.ledger.record("diff", unit="holdout", status="ok" if self.holdout_comparison["parity"] else "failed")
        self.ledger.record("diff", status="ok" if comparison["parity"] else "failed",
                           error="" if comparison["parity"] else f"{oracle['status']}/{python['status']}")
        self.summarize([])
        return comparison

    def mutate(self):
        self.event("mutate", status="started")
        results = []
        items = list(mutants(self.code, self.config["max_mutants"], self.config["seed"]))
        oracle = self.run_oracle("train")
        # One container runs every mutant, each in a fresh copy; the frozen-corpus oracle is reused.
        with tempfile.TemporaryDirectory(prefix="twinrun-mut-") as td:
            stage = Path(td)
            stage.chmod(0o755)
            jobs = []
            for index, item in enumerate(items):
                (stage / f"m{index}").mkdir()
                self.stage_python(stage / f"m{index}", item["python"])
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
        from twinrun.coverage import cobol_coverage, differing_fields, merge_hits, suspects
        from twinrun.evidence import classify_function
        functions = []
        expanded = self.analysis.get("expanded_source", self.source).splitlines()
        comparisons = [("train", self.comparison)] + ([("holdout", self.holdout_comparison)] if self.holdout_comparison else [])
        all_differences = [dict(item, output=name, split=split) for split, comparison in comparisons
                           for name, output in comparison["outputs"].items() for item in output["differences"]]
        parity = all(comparison["parity"] for _, comparison in comparisons)
        traces = [self.oracles[split].get("trace") for split in ("train", "holdout") if split in self.oracles]
        coverage = cobol_coverage(self.analysis, merge_hits(*traces)) if any(traces) else None
        fields, unattributed = set(), False
        for _, comparison in comparisons:
            more, unknown = differing_fields(comparison)
            fields |= more
            unattributed = unattributed or unknown
        attribution = suspects(self.analysis, fields) if not parity else {"fields": [], "direct": [], "upstream": []}
        attribution["unattributed_differences"] = unattributed and not parity
        for paragraph in self.analysis["paragraphs"]:
            name = paragraph["name"]
            pyname = function_name(name)
            metadata = next((m for m in self.metadata if m["name"] == name), {})
            start, end = paragraph.get("start", paragraph["line"]), paragraph.get("end", paragraph["line"])
            function = next((node for node in ast.walk(ast.parse(self.code)) if isinstance(node, ast.FunctionDef) and node.name == pyname), None)
            python_reached, python_branches = coverage_for_function(self.code, pyname, (self.python or {}).get("coverage", {}))
            paragraph_coverage = (coverage or {}).get("paragraphs", {}).get(name)
            reached = bool(paragraph_coverage and paragraph_coverage["reached"])
            ratio = paragraph_coverage["ratio"] if paragraph_coverage else None
            own_mutants = [m for m in mutation_results if m["function"] == pyname]
            survivors = [m for m in own_mutants if m["status"] != "killed"]
            sensitive = any(h.get("kind", h.get("class")) in {"ROUNDED", "TRUNC", "SIZE_ERROR", "SIGN", "DATE", "FILE_STATUS"}
                            and (h.get("paragraph") == name or start <= h.get("line", 0) <= end)
                            for h in self.analysis["hazards"])
            unsupported = any(u.get("paragraph") is None or start <= u["line"] <= end for u in self.analysis["unsupported"])
            role = ("direct" if name in attribution["direct"] else "upstream" if name in attribution["upstream"]
                    else "unattributed" if attribution["unattributed_differences"] else None)
            # Module parity proves nothing per function when the module fails:
            # direct writers of a differing field are FAILING; upstream suspects
            # and everything else are unproven (None), never silently passing.
            function_parity = True if parity else (False if role == "direct" else None)
            # Without mutation evidence we cannot award TESTED.
            trust = classify_function(function_parity, reached, ratio if ratio is not None else -1,
                                      len(survivors) if own_mutants else 1, unsupported=unsupported)
            functions.append({
                "id": pyname, "name": name, "source_lines": [start, end],
                "cobol": "\n".join(expanded[start-1:end]),
                "python": ast.get_source_segment(self.code, function) if function else metadata.get("python", self.code),
                "trust": trust, "sensitive": sensitive,
                "cobol_coverage": paragraph_coverage, "coverage": ratio,
                "branch_coverage": python_branches, "python_reached": python_reached,
                "parity": function_parity, "reached": reached,
                "attribution": role,
                "survivors": len(survivors) if own_mutants else 1, "unsupported": unsupported,
                "records": {"total": self.comparison["total"], "matched": self.comparison["matched"],
                            "mismatched": self.comparison["total"] - self.comparison["matched"]},
                "record_attribution": "Module-level record counts. 'attribution' names data-flow suspects for differing fields, not proven causes.",
                "mutants": {"killed": len(own_mutants)-len(survivors), "total": len(own_mutants), "survivors": survivors},
                "diffs": all_differences, "assumptions": metadata.get("assumptions", []),
                "explanation": metadata.get("explanation", f"Translated from COBOL lines {start}–{end}; inspect assumptions and execution evidence."),
                "model_id": self.config["model"], "prompt_hash": metadata.get("prompt_hash", ""),
            })
        splits = {split: {"parity": c["parity"], "matched": c["matched"], "total": c["total"]} for split, c in comparisons}
        self.result = {**self.comparison, "parity": parity,
                       "matched": sum(c["matched"] for _, c in comparisons),
                       "total": sum(c["total"] for _, c in comparisons),
                       "splits": splits, "cobol_coverage": coverage, "attribution": attribution,
                       "functions": functions, "replayed": self.replay,
                       "claim": "Parity on tested inputs; not proof of equivalence.",
                       "baseline": self.baseline}
        write_json(self.root / "result.json", self.result)
        return self.result

    def validate_candidate(self, response, previous_code):
        """Apply the same static gates as translation to a whole-module proposal.

        Baseline candidates (B1) are plain Python: no cobol_rt gate, but they must
        still parse, define every callee and keep the existing functions.
        """
        if self.baseline:
            candidate = response.get("python") if isinstance(response, dict) else None
            if not isinstance(candidate, str) or not candidate.strip():
                raise ValueError("repair must contain Python")
            try:
                ast.parse(candidate)
            except SyntaxError as exc:
                raise ValueError("invalid Python") from exc
        else:
            candidate = validate_translation(response)["python"]
            validate_file_widths(candidate, self.analysis)
        validate_module(candidate)
        names = lambda code: {n.name for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)}
        missing = names(previous_code) - names(candidate)
        if missing:
            raise ValueError("repair removed paragraph functions: " + ", ".join(sorted(missing)))
        return candidate

    def repair(self, max_attempts=None):
        """Bounded repair that learns from the training split only.

        The prompt includes failing TRAINING records (with expected values). A
        proposal is accepted on training evidence alone; held-out records are
        never shown and only enter the final verdict, so special-casing the
        visible records is exposed rather than rewarded.
        """
        self.event("repair", status="started")
        attempts = max_attempts if max_attempts is not None else self.config["max_repair_attempts"]
        error = ""
        for attempt in range(attempts):
            if self.comparison["parity"]:
                break
            evidence = {key: self.comparison.get(key) for key in ("outputs", "matched", "total", "oracle_status", "python_status")}
            runtime = ("Do not use cobol_rt; write self-contained Python. " if self.baseline else
                       "Use cobol_rt for all numeric and record semantics. ")
            response = self.ask(
                "Repair this complete Python translation of the COBOL program using the failing execution evidence. "
                "Fix the general rule, never special-case specific input values: other unseen records will be checked. "
                + runtime + "Keep every existing function name. "
                "Return JSON python/source_lines/assumptions.\n"
                f"SOURCE (COPY expanded):\n{self.analysis.get('expanded_source', self.source)}\n"
                f"DATA:\n{json.dumps(self.analysis.get('data', []))}\n"
                + ("" if self.baseline else f"RUNTIME API:\n{runtime_reference(self.analysis)}\n")
                + f"PYTHON:\n{self.code}\n"
                f"FAILING TRAINING EVIDENCE:\n{json.dumps(evidence)}\n"
                f"ERROR:\n{(self.python or {}).get('stderr', '')}"
                + (f"\nPREVIOUS PROPOSAL REJECTED: {error}" if error else ""),
                stage="repair", unit=f"attempt-{attempt+1}")
            try:
                proposal = self.validate_candidate(response, self.code)
            except ValueError as exc:
                error = str(exc)
                self.ledger.record("repair", attempt=attempt+1, status="rejected", error=error[:500])
                continue
            oracle, python, comparison = self.execute(proposal)
            previous_bad = {(name, d["record"]) for name, output in self.comparison["outputs"].items() for d in output["differences"]}
            new_bad = {(name, d["record"]) for name, output in comparison["outputs"].items() for d in output["differences"]}
            accept = python["status"] == "ok" and new_bad <= previous_bad and (comparison["parity"] or len(new_bad) < len(previous_bad))
            error = "" if accept else "proposal regressed or did not improve training records"
            self.ledger.record("repair", attempt=attempt+1, status="ok" if accept else "rejected")
            if accept:
                self.code = proposal
                for item in self.metadata:
                    item["repaired"] = True
                self.save_translation("gemini-repaired")
                self.diff()
                if self.mutation_enabled:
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

    def run(self, *, mutation=True, repair=True, generate_inputs=True, model_inputs=False,
            translation=None, stop_after=None):
        started = time.monotonic()
        self.mutation_enabled = mutation
        try:
            self.prepare()
            if stop_after == "analyze":
                self.state("completed")
                return self.analysis
            if generate_inputs or stop_after == "gen-inputs":
                self.generate_inputs(use_model=model_inputs and not self.baseline)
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
            # B0 is a baseline run without repair; B1 is a baseline run with repair.
            if repair and translation is None and stop_after not in {"diff", "mutate"}:
                self.repair()
            self.report()
            self.state("completed")
            self.ledger.record("run", status="ok", latency_ms=(time.monotonic()-started)*1000)
            self.ledger.export_csv(self.root / "ledger.csv")
            return self.result
        except Exception as exc:
            # Do not persist request URLs, headers or arbitrary exception text containing credentials.
            message = str(exc)
            for secret in [*(os.getenv(variable) for variable in KEY_VARIABLES), self._api_key]:
                message = message.replace(secret or "\0", "[REDACTED]")
            self.ledger.record(self.stage, status="failed", error=message[:2000])
            self.state("failed", message[:2000])
            self.ledger.export_csv(self.root / "ledger.csv")
            raise
