"""Artifact and dependency primitives for the modernization pipeline."""

import hashlib
import re
from pathlib import Path


def safe_name(name: str) -> str:
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name)
            or name in {"program.py", "module.cbl", "oracle", "twinrun", "cobol_rt"}):
        raise ValueError(f"invalid or reserved filename: {name!r}")
    return name


def freeze_corpus(inputs: dict[str, str], destination: Path) -> str:
    destination.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    for name, contents in sorted(inputs.items()):
        safe_name(name)
        if not isinstance(contents, str):
            raise ValueError("input contents must be text")
        data = contents.encode("latin1")
        digest.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
        (destination / name).write_bytes(data)
    value = digest.hexdigest()
    (destination / "corpus.sha256").write_text(value + "\n")
    return value


def dependency_order(analysis: dict) -> list[str]:
    edges = {paragraph["name"]: [] for paragraph in analysis["paragraphs"]}
    for call in analysis["calls"]:
        if call["to"] in edges:
            edges[call["from"]].append(call["to"])
    order, active, seen = [], set(), set()
    def visit(name):
        if name in active:
            raise ValueError(f"recursive PERFORM dependency: {name}")
        if name in seen:
            return
        active.add(name)
        for child in edges[name]:
            visit(child)
        active.remove(name)
        seen.add(name)
        order.append(name)
    for name in edges:
        visit(name)
    return order
