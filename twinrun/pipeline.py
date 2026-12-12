"""Artifact and dependency primitives for the modernization pipeline."""

import hashlib
import json
import re
import uuid
from pathlib import Path


def safe_name(name: str) -> str:
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", name)
            or name in {"program.py", "module.cbl", "oracle", "twinrun", "cobol_rt", "corpus.sha256", "corpus.manifest.json"}):
        raise ValueError(f"invalid or reserved filename: {name!r}")
    return name


def freeze_corpus(inputs: dict[str, str], destination: Path) -> str:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".new-" + uuid.uuid4().hex)
    temporary.mkdir()
    digest = hashlib.sha256()
    manifest = {}
    for name, contents in sorted(inputs.items()):
        safe_name(name)
        if not isinstance(contents, str):
            raise ValueError("input contents must be text")
        data = contents.encode("latin1")
        digest.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
        (temporary / name).write_bytes(data)
        manifest[name] = hashlib.sha256(data).hexdigest()
    value = digest.hexdigest()
    (temporary / "corpus.sha256").write_text(value + "\n")
    (temporary / "corpus.manifest.json").write_text(json.dumps(manifest, sort_keys=True))
    backup = None
    if destination.exists():
        if destination.is_symlink() or not (destination / "corpus.sha256").is_file():
            raise ValueError("refusing to replace an unowned corpus directory")
        if any(not item.is_file() or item.is_symlink() for item in destination.iterdir()):
            raise ValueError("corpus must contain only regular snapshot files")
        backup = destination.with_name(destination.name + ".old-" + uuid.uuid4().hex)
        destination.rename(backup)
    temporary.rename(destination)
    if backup:
        for item in backup.iterdir():
            item.unlink()
        backup.rmdir()
    return value


def load_corpus(folder: Path) -> dict[str, str]:
    """Verify a frozen snapshot before any rerun; reject extra/tampered files."""
    manifest = json.loads((folder / "corpus.manifest.json").read_text())
    if set(item.name for item in folder.iterdir()) != set(manifest) | {"corpus.sha256", "corpus.manifest.json"}:
        raise ValueError("corpus snapshot contains missing or unexpected files")
    result, digest = {}, hashlib.sha256()
    for name, expected in sorted(manifest.items()):
        safe_name(name)
        path = folder / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("corpus contains non-regular file")
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"corpus hash mismatch: {name}")
        digest.update(name.encode() + b"\0" + str(len(data)).encode() + b"\0" + data)
        result[name] = data.decode("latin1")
    if digest.hexdigest() != (folder / "corpus.sha256").read_text().strip():
        raise ValueError("corpus manifest hash mismatch")
    return result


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
