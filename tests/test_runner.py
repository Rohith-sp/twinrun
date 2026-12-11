import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess

from twinrun.runner import Sandbox, compare_execution


class RunnerTests(unittest.TestCase):
    def test_sandbox_command_has_security_limits_and_no_secrets(self):
        with tempfile.TemporaryDirectory() as td:
            sandbox = Sandbox(timeout=2)
            command = sandbox.command(Path(td), ["python", "program.py"], "test-container")
            self.assertIn("--network=none", command)
            self.assertIn("--read-only", command)
            self.assertIn("--cap-drop=ALL", command)
            self.assertIn("--memory=256m", command)
            self.assertIn("--pids-limit=64", command)
            self.assertNotIn("GEMINI_API_KEY", " ".join(command))

    def test_timeout_is_a_result_and_container_is_removed(self):
        with tempfile.TemporaryDirectory() as td:
            with patch("twinrun.runner.subprocess.run", side_effect=[
                subprocess.TimeoutExpired(["docker"], 1), subprocess.CompletedProcess([], 0)
            ]) as run:
                result = Sandbox(timeout=1).run(Path(td), ["python", "hang.py"])
            self.assertEqual(result["status"], "timeout")
            self.assertIn("rm", run.call_args_list[-1].args[0])

    def test_crashing_program_cannot_receive_parity(self):
        good = {"status": "ok", "stdout": "same", "stderr": "", "exit_code": 0, "files": {}}
        bad = {**good, "status": "crash", "exit_code": 1}
        self.assertFalse(compare_execution(good, bad)["parity"])

    def test_file_mismatch_is_reported_even_if_stdout_matches(self):
        left = {"status": "ok", "stdout": "", "stderr": "", "exit_code": 0, "files": {"out.dat": "abc\n"}}
        right = {**left, "files": {"out.dat": "def\n"}}
        result = compare_execution(left, right)
        self.assertFalse(result["parity"])
        self.assertEqual(result["outputs"]["out.dat"]["differences"][0]["record"], 1)
