import json
import tempfile
import unittest
from pathlib import Path


class EvidenceTests(unittest.TestCase):
    def test_classification(self):
        from twinrun.evidence import classify_function
        self.assertEqual(classify_function(True, True, 1, 0), "TESTED")
        self.assertEqual(classify_function(True, True, .5, 0), "PARTIAL")
        self.assertEqual(classify_function(True, True, 1, 1), "PARTIAL")
        for args in [(False, True, 1, 0), (True, False, 1, 0), (True, True, 1, 0, True)]:
            self.assertEqual(classify_function(*args), "UNTESTED")

    def test_report_escaped_and_existing_provenance_preserved(self):
        from twinrun.evidence import generate_report
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "result.json").write_text(json.dumps({"functions": [
                {"id": "<script>", "parity": True, "reached": True, "branch_coverage": 1,
                 "survivors": 0, "python": "<unsafe>"}], "replay": True}))
            (root / "analysis.json").write_text("{}")
            (root / "ledger.jsonl").write_text('{"status":"failed","stage":"translate"}\n')
            (root / "provenance.json").write_text('{"original":true}')
            report = generate_report(root)
            html = Path(report).read_text()
            self.assertIn("&lt;script&gt;", html)
            self.assertNotIn("<unsafe>", html)
            self.assertIn("TESTED", html)
            self.assertIn("prerecorded", html)
            self.assertTrue((root / "ledger.csv").exists())
            self.assertTrue((root / "decisions.jsonl").exists())
            self.assertEqual((root / "provenance.json").read_text(), '{"original":true}')

    def test_decisions_require_evidence_and_sensitive_signoff_and_rerun(self):
        from twinrun.evidence import append_decision
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with self.assertRaises(ValueError):
                append_decision(root, "F", "accept", "Ada")
            (root / "result.json").write_text(json.dumps({"functions": [
                {"id": "F", "parity": True, "reached": True, "branch_coverage": 1,
                 "survivors": 0, "sensitive": True}]}))
            with self.assertRaises(ValueError):
                append_decision(root, "F", "accept", "Ada")
            append_decision(root, "F", "accept", "Ada", reason="Reviewed rounding", signoff=True)
            with self.assertRaises(ValueError):
                append_decision(root, "F", "edit", "Ada", python="pass")
            calls = []
            append_decision(root, "F", "edit", "Ada", python="pass",
                            rerun=lambda function_id, code: calls.append((function_id, code)) or {
                                "parity": False, "reached": True, "branch_coverage": 1, "survivors": 0})
            self.assertEqual(calls, [("F", "pass")])
            rows = [json.loads(line) for line in (root / "decisions.jsonl").read_text().splitlines()]
            self.assertEqual(rows[-1]["trust"], "UNTESTED")
            self.assertTrue(rows[-1]["timestamp"])
            self.assertEqual(rows[-1]["reviewer"], "Ada")

    def test_report_and_acceptance_use_failed_edit_not_stale_result(self):
        from twinrun.evidence import append_decision, generate_report
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "result.json").write_text(json.dumps({"functions": [
                {"id": "F", "parity": True, "reached": True, "branch_coverage": 1, "survivors": 0}]}))
            append_decision(root, "F", "edit", "Ada", python="pass", rerun=lambda *a: {
                "parity": False, "reached": True, "branch_coverage": 1, "survivors": 0})
            with self.assertRaises(ValueError):
                append_decision(root, "F", "accept", "Ada")
            self.assertIn("F — UNTESTED", generate_report(root).read_text())

    def test_new_sensitive_edit_requires_signoff(self):
        from twinrun.evidence import append_decision
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                append_decision(Path(directory), "F", "accept", "Ada", python="pass",
                                rerun=lambda *a: {"parity": True, "reached": True,
                                                 "branch_coverage": 1, "survivors": 0, "sensitive": True})

    def test_replayed_result_and_provenance_generation_enrichment(self):
        from twinrun.evidence import generate_report
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "result.json").write_text('{"replayed":true}')
            event = {"unit": "F", "model_id": "gemini-test", "prompt_hash": "abc",
                     "attempt": 2, "status": "ok"}
            (root / "ledger.jsonl").write_text(json.dumps(event) + "\n")
            (root / "provenance.json").write_text(json.dumps({
                "source": "original.cbl", "custom": {"keep": True}}))
            self.assertIn("prerecorded", generate_report(root).read_text())
            provenance = json.loads((root / "provenance.json").read_text())
            self.assertEqual(provenance["source"], "original.cbl")
            self.assertEqual(provenance["custom"], {"keep": True})
            self.assertEqual(provenance["generations"], [event])
            (root / "ledger.jsonl").write_text(json.dumps({**event, "attempt": 3}) + "\n")
            generate_report(root)
            self.assertEqual(json.loads((root / "provenance.json").read_text())["generations"], [event])
