"""Deterministic trust, an escaped static evidence pack, and human decisions."""

import hashlib
import html
import json
import math
from datetime import datetime, timezone
from pathlib import Path

from twinrun.ledger import export_events


SENSITIVE_HAZARDS = {"ROUNDED", "TRUNC", "SIZE_ERROR", "SIGN", "DATE", "FILE_STATUS"}


def classify_function(parity, reached: bool, coverage: float,
                      survivors: int, unsupported: bool = False) -> str:
    """Deterministic trust label.

    parity: True (module parity on train and held-out records), False (module
    differs and this function is a data-flow suspect), None (module differs,
    function not implicated: unproven either way). coverage: COBOL statement
    coverage of the paragraph under the corpus, measured on the oracle.
    """
    if parity is False:
        return "FAILING"
    if (parity is not True or reached is not True or unsupported
            or type(coverage) not in (int, float)
            or not math.isfinite(coverage) or not 0 <= coverage <= 1
            or type(survivors) is not int or survivors < 0):
        return "UNTESTED"
    return "TESTED" if coverage == 1 and survivors == 0 else "PARTIAL"


def _load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _functions(result):
    functions = result.get("functions", [])
    if isinstance(functions, dict):
        return [{"id": key, **value} for key, value in functions.items()]
    return functions if isinstance(functions, list) else []


def _identity(function):
    return function.get("id", function.get("function_id", function.get("name", "")))


def _file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _snapshot(run_dir):
    """Bind callback evidence to execution output and the exact input artifacts.

    Fingerprint both actual files and provenance identities: neither a stale
    manifest nor an independently updated manifest may restore an old verdict.
    Report-only provenance enrichment deliberately does not change this identity.
    """
    provenance = _load(run_dir / "provenance.json", {})
    corpus = run_dir / "corpus"
    corpus_hash = provenance.get("corpus_sha256")
    if corpus.is_dir():
        digest = hashlib.sha256()
        for path in sorted(corpus.rglob("*")):
            if path.is_file():
                data = path.read_bytes()
                digest.update(path.relative_to(corpus).as_posix().encode()
                              + b"\0" + str(len(data)).encode() + b"\0" + data)
        corpus_hash = digest.hexdigest()
    identity = {key: provenance[key] for key in
                ("source_sha256", "translation_sha256", "corpus_sha256", "copybooks")
                if key in provenance}
    return {
        "run_evidence_hash": _file_hash(run_dir / "result.json"),
        "source_hash": _file_hash(run_dir / "source.cbl") or provenance.get("source_sha256"),
        "translation_hash": (_file_hash(run_dir / "translation" / "program.py")
                             or provenance.get("translation_sha256")),
        "corpus_hash": corpus_hash,
        "provenance_identity_hash": hashlib.sha256(
            json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
    }


def _current_rerun(decision, snapshot):
    # Legacy/unbound rows remain visible in the audit trail, never as live evidence.
    return (snapshot["run_evidence_hash"] is not None and decision.get("rerun") is True
            and isinstance(decision.get("evidence"), dict)
            and all(key in decision and decision[key] == value for key, value in snapshot.items()))


def _trust(function):
    # New results carry COBOL-side "coverage"; legacy rows only had Python branch coverage.
    coverage = function["coverage"] if "coverage" in function else function.get("branch_coverage", -1)
    return classify_function(function.get("parity", False), function.get("reached", False),
                             coverage if coverage is not None else -1, function.get("survivors", -1),
                             function.get("unsupported", False))


def _sensitive(function, analysis=None):
    hazards = function.get("hazards", [])
    if function.get("sensitive") or "SENSITIVE" in function.get("labels", []):
        return True
    if analysis:
        # Associate hazards by function identity or source range; if unlocated,
        # conservatively require sign-off instead of silently dropping the hazard.
        lines = function.get("source_lines", [])
        for hazard in analysis.get("hazards", []):
            owner = hazard.get("function_id", hazard.get("paragraph", hazard.get("function")))
            line = hazard.get("line")
            if (owner == _identity(function)
                    or owner is None and (not lines or line is None or lines[0] <= line <= lines[-1])):
                hazards = hazards + [hazard]
    return any((item.get("kind") if isinstance(item, dict) else item) in SENSITIVE_HAZARDS for item in hazards)


def generate_report(run_dir: Path):
    """Regenerate report/CSV, preserving provenance keys while filling generation metadata."""
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    result = _load(run_dir / "result.json", {})
    analysis = _load(run_dir / "analysis.json", {})
    ledger = run_dir / "ledger.jsonl"
    events = [json.loads(line) for line in ledger.read_text().splitlines() if line.strip()] if ledger.exists() else []
    export_events(ledger, run_dir / "ledger.csv")
    (run_dir / "decisions.jsonl").touch(exist_ok=True)
    prerecorded = result.get("replay") or result.get("replayed") or result.get("prerecorded") or any(
        event.get("status") == "replayed" or event.get("prerecorded") for event in events)
    escape = lambda value: html.escape(str(value), quote=True)
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>TwinRun evidence</title>',
             "<h1>TwinRun evidence</h1>",
             "<p>prerecorded — offline replay</p>" if prerecorded else "<p>Live run evidence</p>",
             "<p>Generated Python is a proposal, not proof of equivalence. TESTED means parity "
             "on training and held-out corpus records, every COBOL statement of the paragraph "
             "executed by the oracle, and no surviving injected mutants. PARTIAL means parity with "
             "unexecuted COBOL statements or surviving mutants. FAILING means outputs differ and the "
             "function writes, directly or upstream, a differing field (a data-flow suspect, not a "
             "proven cause). UNTESTED means missing evidence, unsupported constructs, or a failing "
             "module in which this function is not implicated. SENSITIVE is "
             "independent and requires human sign-off. Mutation survivors may include equivalent "
             "mutants; review them rather than assuming they are faults. These checks establish "
             "parity on tested inputs only, never equivalence on unseen inputs.</p>",
             "<h2>Generated and tested functions</h2>"]
    functions = _functions(result)
    snapshot = _snapshot(run_dir)
    for line in (run_dir / "decisions.jsonl").read_text().splitlines():
        decision = json.loads(line)
        if _current_rerun(decision, snapshot):
            for index, function in enumerate(functions):
                if _identity(function) == decision.get("function_id"):
                    # Do not inherit absent checks from the old passing result.
                    metadata = {key: function[key] for key in
                                ("id", "function_id", "name", "source_lines", "hazards") if key in function}
                    functions[index] = {**metadata, **decision["evidence"],
                                        "python": decision.get("python", ""),
                                        "sensitive": decision.get("sensitive", False)}
    if not functions:
        parts.append("<p>UNTESTED: no per-function evidence available.</p>")
    for function in functions:
        parts.extend([f"<section><h3>{escape(_identity(function))} — {_trust(function)}"
                      f"{' SENSITIVE' if _sensitive(function, analysis) else ''}</h3>",
                      "<h4>Generated proposal and run evidence</h4><pre>",
                      escape(json.dumps(function, indent=2, sort_keys=True)), "</pre></section>"])
    parts.extend(["<h2>Analysis and unresolved uncertainty</h2><pre>",
                  escape(json.dumps(analysis, indent=2, sort_keys=True)), "</pre>",
                  "<h2>All ledger events (including retries and failures)</h2><pre>",
                  escape(json.dumps(events, indent=2, sort_keys=True)), "</pre>",
                  "<h2>Human decisions</h2><pre>",
                  escape((run_dir / "decisions.jsonl").read_text()), "</pre></html>"])
    report = run_dir / "report.html"
    report.write_text("".join(parts), encoding="utf-8")
    provenance = run_dir / "provenance.json"
    generations = [{key: event.get(key) for key in
                    ("unit", "model_id", "prompt_hash", "attempt", "status")}
                   for event in events if event.get("model_id")]
    if provenance.exists() and generations:
        manifest = _load(provenance, {})
        if "generations" not in manifest:
            manifest["generations"] = generations
            provenance.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
    if not provenance.exists():
        manifest = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "source": result.get("source", analysis.get("source", "unknown")),
            "licence": result.get("licence", result.get("license", "unknown")),
            "commit": result.get("commit", "unknown"),
            "artifacts": {name: hashlib.sha256((run_dir / name).read_bytes()).hexdigest()
                          for name in ("result.json", "analysis.json", "ledger.jsonl")
                          if (run_dir / name).exists()},
            "generations": generations,
            "prerecorded": bool(prerecorded),
        }
        # Exclusive creation also protects a manifest created by a concurrent report.
        try:
            with provenance.open("x", encoding="utf-8") as stream:
                json.dump(manifest, stream, indent=2, sort_keys=True)
        except FileExistsError:
            pass
    return report


def append_decision(run_dir, function_id, kind, reviewer, *, sensitive=False, reason="",
                    signoff=False, python=None, rerun=None):
    """Append a reviewed decision; rerun(function_id, python) returns fresh evidence.

    Acceptance requires complete TESTED evidence. Edited code cannot inherit an old
    result. Callback evidence overlays only the unchanged execution snapshot and
    source/translation/corpus identity it was recorded against; fresh results win.
    """
    run_dir = Path(run_dir)
    if kind not in {"accept", "edit", "reject"}:
        raise ValueError("decision must be accept, edit, or reject")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer is required")
    if not isinstance(reason, str):
        raise ValueError("reason must be typed text")
    result = _load(run_dir / "result.json", {})
    function = next((item for item in _functions(result) if _identity(item) == function_id), {})
    analysis = _load(run_dir / "analysis.json", {})
    sensitive = bool(sensitive or _sensitive(function, analysis))
    evidence = function
    snapshot = _snapshot(run_dir)
    path = run_dir / "decisions.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            previous = json.loads(line)
            if previous.get("function_id") == function_id and _current_rerun(previous, snapshot):
                evidence = previous["evidence"]
                sensitive = sensitive or previous.get("sensitive", False)
    if kind == "edit" and python is None:
        raise ValueError("editing requires Python and a rerun")
    if python is not None:
        if not isinstance(python, str) or not python.strip() or not callable(rerun):
            raise ValueError("editing requires Python and a rerun callback")
        # Let callback failures propagate: no tested/accepted decision is written.
        evidence = rerun(function_id, python)
        if not isinstance(evidence, dict):
            raise ValueError("rerun must return per-function evidence")
    trust = _trust(evidence)
    sensitive = sensitive or _sensitive(evidence, analysis)
    if kind == "accept":
        if trust != "TESTED":
            raise ValueError("acceptance requires complete passing evidence")
        if sensitive and (signoff is not True or not reason.strip()):
            raise ValueError("sensitive acceptance requires sign-off and a typed reason")
    row = {"timestamp": datetime.now(timezone.utc).isoformat(), "reviewer": reviewer.strip(),
           "function_id": function_id, "kind": kind, "sensitive": sensitive,
           "reason": reason, "signoff": signoff is True, "trust": trust, "evidence": evidence,
           **_snapshot(run_dir)}
    if python is not None:
        row["python"] = python
        row["python_hash"] = hashlib.sha256(python.encode()).hexdigest()
        row["rerun"] = True
    run_dir.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
    return row
