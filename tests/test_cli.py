import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from twinrun.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.env_loader = patch("twinrun.cli.load_env")
        self.env_loader.start()
        self.addCleanup(self.env_loader.stop)
    def test_analyze_writes_real_artifacts_without_api_key(self):
        with tempfile.TemporaryDirectory() as td:
            module = Path(td) / "sample.cbl"
            module.write_text("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. SAMPLE.\n       PROCEDURE DIVISION.\n       MAIN-PARA.\n           STOP RUN.\n")
            output = Path(td) / "result"
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["analyze", str(module), "--public-source", "--run-dir", str(output)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads((output / "analysis.json").read_text())["paragraphs"][0]["name"], "MAIN-PARA")

    def test_missing_source_returns_nonzero_clear_error(self):
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            code = main(["analyze", "/missing/source.cbl", "--public-source"])
        self.assertEqual(code, 1)
        self.assertIn("source.cbl", errors.getvalue())
