import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import subprocess
import os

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

    def test_different_record_separators_are_not_byte_parity(self):
        left = {"status": "ok", "stdout": "a\n", "stderr": "", "exit_code": 0, "files": {}}
        self.assertFalse(compare_execution(left, {**left, "stdout": "a\r\n"})["parity"])

    def test_deleted_inputs_differ_from_unchanged_inputs(self):
        left = {"status": "ok", "stdout": "", "stderr": "", "exit_code": 0, "files": {}}
        self.assertFalse(compare_execution(left, {**left, "deleted_files": ["input.dat"]})["parity"])

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_output_limit_is_not_a_silent_truncated_success(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            directory.chmod(0o755)
            (directory / "program.py").write_text("print('X' * 1100000)\n")
            result = Sandbox().run(directory, ["python", "program.py"])
            self.assertEqual(result["status"], "output_limit")

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_batch_runs_jobs_in_isolated_copies_in_one_container(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            directory.chmod(0o755)
            for name, text in (("a", "open('out.txt','w').write('A')\nprint('a')\n"), ("b", "import os\nprint(os.path.exists('out.txt'))\n")):
                (directory / name).mkdir()
                (directory / name / "program.py").write_text(text)
            results = Sandbox().run_many(directory, [{"dir": n, "argv": ["python", "program.py"]} for n in ("a", "b")])
            self.assertEqual([r["stdout"] for r in results], ["a\n", "False\n"])
            self.assertEqual(results[0]["files"], {"out.txt": "A"})

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_timeout_kills_grandchild_processes(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            directory.chmod(0o755)
            (directory / "program.py").write_text(
                "import subprocess, time\nsubprocess.Popen(['sleep','60'])\ntime.sleep(60)\n")
            result = Sandbox().run(directory, ["python", "program.py"])
            self.assertEqual(result["status"], "timeout")

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_modified_input_files_are_captured_as_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            directory.chmod(0o755)
            (directory / "input.dat").write_text("original")
            (directory / "program.py").write_text("open('input.dat', 'w').write('modified')\n")
            result = Sandbox().run(directory, ["python", "program.py"])
            self.assertEqual(result["files"]["input.dat"], "modified")

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_application_dotfiles_are_not_hidden_from_comparison(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            directory.chmod(0o755)
            (directory / "program.py").write_text("open('.out.dat', 'w').write('evidence')\n")
            result = Sandbox().run(directory, ["python", "program.py"])
            self.assertEqual(result["files"][".out.dat"], "evidence")
