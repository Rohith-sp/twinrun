"""Append-only, secret-free event ledger and lossless CSV export."""

import csv
import fcntl
import json
from datetime import datetime, timezone
from pathlib import Path


COLUMNS = [
    "run_id", "seq", "timestamp", "module", "config", "stage", "unit",
    "model_id", "prompt_hash", "attempt", "input_tokens", "output_tokens",
    "cost_usd", "latency_ms", "status", "error",
]


def _clean(value):
    if isinstance(value, dict):
        return {key: _clean(item) for key, item in value.items()
                if not any(word in str(key).lower() for word in
                           ("secret", "password", "api_key", "apikey", "authorization",
                            "credential", "prompt", "response", "python"))
                and str(key).lower() not in {"token", "access_token"}}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    return value


def export_events(source, destination):
    """Export every event, retaining optional fields and failures."""
    source, destination = Path(source), Path(destination)
    rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()] if source.exists() else []
    columns = COLUMNS + sorted({key for row in rows for key in row} - set(COLUMNS))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, sort_keys=True) if isinstance(value, (dict, list))
                             else value for key, value in row.items()})
    return destination


class Ledger:
    def __init__(self, path, run_id, module, config):
        self.path = Path(path)
        self.run_id, self.module, self.config = run_id, module, _clean(config)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, stage, **fields):
        # Lock the read/sequence/append operation across processes as well as threads.
        with self.path.open("a+", encoding="utf-8") as stream:
            fcntl.flock(stream, fcntl.LOCK_EX)
            stream.seek(0)
            seq = max((json.loads(line).get("seq", 0) for line in stream if line.strip()), default=0) + 1
            row = {**_clean(fields), "run_id": self.run_id, "seq": seq,
                   "timestamp": datetime.now(timezone.utc).isoformat(),
                   "module": self.module, "config": self.config, "stage": stage}
            # A prompt's digest is safe; its contents are deliberately not accepted.
            if "prompt_hash" in fields:
                row["prompt_hash"] = fields["prompt_hash"]
            stream.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")
            stream.flush()
        return row

    def export_csv(self, path=None):
        return export_events(self.path, path or self.path.with_suffix(".csv"))
