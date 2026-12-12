"""Independent reference checks; opt in to execution inside Docker only."""

import json
import hashlib
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from decimal import Decimal

from twinrun.runner import Sandbox
from twinrun.runtime import assign_decimal


ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = os.environ.get("TWINRUN_INTEGRATION") == "1"
COMPILE_RUN = (
    "import subprocess; "
    "subprocess.run(['cobc','-x','-fixed','-I','copybooks',"
    "'program.cbl','-o','/work/.twinrun-oracle'],check=True); "
    "subprocess.run(['/work/.twinrun-oracle'],check=True)"
)


class SampleFixtureTests(unittest.TestCase):
    def test_complete_public_sample_fixtures(self):
        for name in ("m1_interest", "m2_carddemo"):
            with self.subTest(sample=name):
                sample = ROOT / "samples" / name
                self.assertTrue((sample / "manifest.json").is_file())
                manifest = json.loads((sample / "manifest.json").read_text())
                self.assertEqual(manifest["source"], "program.cbl")
                self.assertTrue(manifest["public_source"])
                self.assertTrue((sample / manifest["source"]).is_file())
                self.assertTrue(list((sample / manifest["copybooks"]).glob("*")))
                self.assertTrue((sample / manifest["inputs"] / "input.dat").is_file())
                self.assertTrue((sample / "reference.py").is_file())

    def test_seed_layouts_and_retained_upstream_hashes(self):
        for name, width, count in (("m1_interest", 39, 8), ("m2_carddemo", 500, 2)):
            sample = ROOT / "samples" / name
            records = (sample / "inputs" / "input.dat").read_bytes().splitlines()
            self.assertEqual(len(records), count)
            self.assertTrue(all(len(record) == width for record in records))
            self.assertTrue(all(record.isascii() for record in records))
        sample = ROOT / "samples" / "m2_carddemo"
        for line in (sample / "upstream.sha256").read_text().splitlines():
            digest, filename = line.split()
            self.assertEqual(hashlib.sha256((sample / filename).read_bytes()).hexdigest(), digest)


@unittest.skipUnless(INTEGRATION, "set TWINRUN_INTEGRATION=1; Docker runtime required")
class GnuCobolConformanceTests(unittest.TestCase):
    def test_decimal_assignment_matches_actual_gnucobol(self):
        # Replacing ROUND_HALF_UP with half-even, or ROUND_DOWN with floor,
        # must fail these oracle comparisons.
        cases = [
            ("0.125", True), ("-0.125", True),
            ("1.239", False), ("-1.239", False),
            ("9.994", True), ("-9.994", True),
            ("9.995", True), ("-9.995", True),
        ]
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            work.chmod(0o755)  # Sandbox UID 65534 must traverse the bind mount.
            (work / "copybooks").mkdir()
            statements = []
            for value, rounded in cases:
                statements.extend([
                    '           MOVE "N" TO OVERFLOW-FLAG',
                    f"           COMPUTE RESULT {'ROUNDED ' if rounded else ''}",
                    f"               = {value}",
                    '               ON SIZE ERROR MOVE "Y" TO OVERFLOW-FLAG',
                    "           END-COMPUTE",
                    '           IF OVERFLOW-FLAG = "Y"',
                    '               DISPLAY "SIZE"',
                    "           ELSE",
                    "               MOVE RESULT TO EDITED",
                    "               DISPLAY EDITED",
                    "           END-IF",
                ])
            source = [
                "       IDENTIFICATION DIVISION.",
                "       PROGRAM-ID. CONFORM.",
                "       DATA DIVISION.",
                "       WORKING-STORAGE SECTION.",
                "       01 RESULT PIC S9V99.",
                "       01 EDITED PIC +9.99.",
                "       01 OVERFLOW-FLAG PIC X.",
                "       PROCEDURE DIVISION.",
                *statements,
                "           STOP RUN.",
            ]
            (work / "program.cbl").write_text("\n".join(source) + "\n")
            result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
        self.assertEqual(result["status"], "ok", result)
        expected = []
        for value, rounded in cases:
            try:
                expected.append(
                    f"{assign_decimal(Decimal(value), 3, 2, rounded=rounded):+.2f}"
                )
            except OverflowError:
                expected.append("SIZE")
        self.assertEqual(result["stdout"].splitlines(), expected)

    def test_current_samples_match_independent_references(self):
        for name in ("m1_interest", "m2_carddemo"):
            with self.subTest(sample=name), tempfile.TemporaryDirectory() as directory:
                sample = ROOT / "samples" / name
                work = Path(directory)
                work.chmod(0o755)
                shutil.copy(sample / "program.cbl", work)
                shutil.copy(sample / "reference.py", work)
                shutil.copytree(sample / "copybooks", work / "copybooks")
                for path in (sample / "inputs").iterdir():
                    shutil.copy(path, work / path.name)
                oracle = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
                reference = Sandbox().run(work, ["python", "reference.py"])
                self.assertEqual(oracle["status"], "ok", oracle)
                self.assertEqual(reference["status"], "ok", reference)
                self.assertEqual(oracle["stdout"], reference["stdout"])
                self.assertEqual(oracle["files"], reference["files"])
                expected = json.loads(
                    (ROOT / "eval" / "fixtures" / f"{name}.json").read_text()
                )
                if "stdout_lines" in expected:
                    inputs = (sample / "inputs" / "input.dat").read_text().splitlines()
                    expected_stdout = "".join(
                        (inputs[line["input_record"]] if isinstance(line, dict) else line)
                        + "\n" for line in expected["stdout_lines"]
                    )
                else:
                    expected_stdout = expected["stdout"]
                self.assertEqual(oracle["stdout"], expected_stdout)
                self.assertEqual(oracle["files"], expected["files"])
