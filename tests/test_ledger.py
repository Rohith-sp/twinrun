import csv
import json
import tempfile
import unittest
from pathlib import Path


class LedgerTests(unittest.TestCase):
    def test_jsonl_sequence_restart_csv_and_redaction(self):
        from twinrun.ledger import Ledger
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "ledger.jsonl"
            ledger = Ledger(path, "r", "M1", {"api_key": "secret", "seed": 2})
            ledger.record("translate", status="failed", error="TimeoutError", api_key="secret")
            Ledger(path, "r", "M1", {}).record("diff", status="ok")
            rows = [json.loads(line) for line in path.read_text().splitlines()]
            self.assertEqual([row["seq"] for row in rows], [1, 2])
            self.assertNotIn("secret", path.read_text())
            with ledger.export_csv().open() as stream:
                exported = list(csv.DictReader(stream))
            self.assertEqual(len(exported), 2)
            self.assertEqual(exported[0]["status"], "failed")
