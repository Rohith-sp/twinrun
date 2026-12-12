import os
from unittest import mock
import tempfile
import unittest
from pathlib import Path
import json
from fastapi.testclient import TestClient

from twinrun.api import create_app

SOURCE = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. SAMPLE.
       PROCEDURE DIVISION.
       MAIN-PARA.
           STOP RUN.
"""


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(Path(self.temp.name)))

    def tearDown(self):
        self.temp.cleanup()

    def test_analyze_requires_public_source_confirmation(self):
        response = self.client.post("/api/analyze", json={"name": "test.cbl", "source": SOURCE})
        self.assertEqual(response.status_code, 422)

    def test_analyze_returns_real_paragraphs(self):
        response = self.client.post("/api/analyze", json={"name": "test.cbl", "source": SOURCE, "public_source": True})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["paragraphs"][0]["name"], "MAIN-PARA")

    def test_path_traversal_in_copybooks_is_rejected(self):
        response = self.client.post("/api/analyze", json={
            "name": "test.cbl", "source": SOURCE, "public_source": True, "copybooks": {"../secret": "x"}})
        self.assertEqual(response.status_code, 422)

    def test_missing_run_returns_404(self):
        self.assertEqual(self.client.get("/api/runs/" + "a"*32).status_code, 404)

    def test_invalid_source_never_starts_a_run(self):
        response = self.client.post("/api/runs", json={"name": "test.cbl", "source": "bad", "public_source": True})
        self.assertEqual(response.status_code, 422)

    def test_invalid_edit_does_not_erase_completed_state(self):
        run_id = "b" * 32
        folder = Path(self.temp.name) / "test" / run_id
        (folder / "translation").mkdir(parents=True)
        (folder / "state.json").write_text(json.dumps({"status": "completed", "stage": "report"}))
        (folder / "request.json").write_text(json.dumps({
            "name": "test.cbl", "source": SOURCE, "inputs": {}, "copybooks": {}, "public_source": True}))
        (folder / "analysis.json").write_text("{}")
        (folder / "translation/functions.json").write_text("[]")
        (folder / "translation/program.py").write_text("def main_para(state):\n    return\n")
        (folder / "result.json").write_text(json.dumps({"functions": [{"id": "main_para"}]}))
        response = self.client.post(f"/api/runs/{run_id}/decisions", json={
            "function_id": "main_para", "kind": "edited", "reviewer": "tester", "python": "not Python !"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(json.loads((folder / "state.json").read_text())["status"], "completed")

    def test_review_token_gate(self):
        body = {"function_id": "x", "kind": "rejected", "reviewer": "t"}
        with mock.patch.dict(os.environ, {"TWINRUN_REVIEW_TOKEN": "s3cret"}):
            run = "c" * 32
            self.assertEqual(self.client.post(f"/api/runs/{run}/decisions", json=body).status_code, 401)
            self.assertEqual(self.client.post(f"/api/runs/{run}/decisions", json=body,
                                              headers={"X-Review-Token": "wrong"}).status_code, 401)
            self.assertEqual(self.client.post(f"/api/runs/{run}/decisions", json=body,
                                              headers={"X-Review-Token": "s3cret"}).status_code, 404)

