import os
import tempfile
import unittest
from pathlib import Path

from twinrun.analyze import analyze


def program(body, data="", extra=""):
    return ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TESTER.\n" + extra
            + "       DATA DIVISION.\n       WORKING-STORAGE SECTION.\n" + data
            + "       PROCEDURE DIVISION.\n" + body)


class DocumentationParagraphTests(unittest.TestCase):
    def test_identification_documentation_paragraphs_are_accepted(self):
        extra = "       AUTHOR.        AWS.\n       DATE-WRITTEN.  2024-01-01.\n"
        report = analyze(program("       MAIN-PARA.\n           STOP RUN.\n", extra=extra))
        self.assertEqual(report["unsupported"], [])

    def test_other_pre_data_text_still_rejected(self):
        report = analyze(program("       MAIN-PARA.\n           STOP RUN.\n", extra="       MYSTERY SECTION.\n"))
        self.assertIn("DECLARATIVE SYNTAX", {u["construct"] for u in report["unsupported"]})


class DigitLeadingParagraphTests(unittest.TestCase):
    BODY = ("       0000-MAIN.\n           PERFORM 1000-STEP\n           STOP RUN.\n"
            "       1000-STEP.\n           ADD 1 TO N.\n")
    DATA = "       01  N PIC 9(3) VALUE 0.\n"

    def test_digit_leading_paragraphs_split_and_resolve(self):
        report = analyze(program(self.BODY, data=self.DATA))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual([p["name"] for p in report["paragraphs"]], ["0000-MAIN", "1000-STEP"])
        self.assertEqual(report["calls"][0]["to"], "1000-STEP")

    def test_unknown_digit_leading_target_still_rejected(self):
        body = "       0000-MAIN.\n           PERFORM 2000-NOPE\n           STOP RUN.\n"
        report = analyze(program(body))
        self.assertIn("UNRESOLVED PERFORM", {u["construct"] for u in report["unsupported"]})

    def test_python_name_is_valid_identifier(self):
        from twinrun.engine import function_name
        self.assertEqual(function_name("1000-STEP"), "p_1000_step")
        self.assertTrue(function_name("0000-MAIN").isidentifier())


@unittest.skipUnless(os.environ.get("TWINRUN_INTEGRATION") == "1", "set TWINRUN_INTEGRATION=1; Docker runtime required")
class GnuCobolConformance(unittest.TestCase):
    def test_digit_leading_paragraphs_run_in_gnucobol(self):
        from tests.test_conformance import COMPILE_RUN
        from twinrun.runner import Sandbox
        body = ("       0000-MAIN.\n           PERFORM 1000-STEP\n           PERFORM 1000-STEP\n"
                "           DISPLAY N\n           STOP RUN.\n"
                "       1000-STEP.\n           ADD 1 TO N.\n")
        source = program(body, data="       01  N PIC 9(3) VALUE 0.\n")
        self.assertEqual(analyze(source)["unsupported"], [])
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            work.chmod(0o755)
            (work / "copybooks").mkdir()
            (work / "program.cbl").write_text(source)
            result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["stdout"].strip(), "002")


READ_INTO = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. RDINTO.
       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT IN-FILE ASSIGN TO 'input.dat'
               ORGANIZATION IS SEQUENTIAL
               FILE STATUS IS IN-STATUS.
       DATA DIVISION.
       FILE SECTION.
       FD  IN-FILE.
       01  IN-REC PIC X(4).
       WORKING-STORAGE SECTION.
       01  IN-STATUS PIC XX.
       01  WS-COPY PIC X(4).
       PROCEDURE DIVISION.
           OPEN INPUT IN-FILE
           READ IN-FILE INTO WS-COPY
           DISPLAY WS-COPY
           READ IN-FILE INTO WS-COPY
           DISPLAY IN-STATUS
           CLOSE IN-FILE
           STOP RUN.
"""


class ReadIntoTests(unittest.TestCase):
    def test_read_into_accepted_and_target_written(self):
        report = analyze(READ_INTO)
        self.assertEqual(report["unsupported"], [])
        node = next(n for n in report["paragraphs"] if n["name"] == "__MAIN__")
        self.assertIn("WS-COPY", node["writes"])
        self.assertIn("IN-REC", node["writes"])

    @unittest.skipUnless(os.environ.get("TWINRUN_INTEGRATION") == "1", "Docker runtime required")
    def test_read_into_matches_gnucobol(self):
        from tests.test_conformance import COMPILE_RUN
        from twinrun.runner import Sandbox
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            work.chmod(0o755)
            (work / "copybooks").mkdir()
            (work / "program.cbl").write_text(READ_INTO)
            (work / "input.dat").write_bytes(b"ABCD")
            result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["stdout"].split(), ["ABCD", "10"])


if __name__ == "__main__":
    unittest.main()
