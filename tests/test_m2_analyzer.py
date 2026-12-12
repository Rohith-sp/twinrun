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


CLASS_COND = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. CLS.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  CODE-X PIC XX.
       01  FLAG-X PIC X.
       01  NUM-9 PIC 99.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE '{value}' TO CODE-X
           MOVE '9' TO FLAG-X
           IF  {subject} NOT NUMERIC
           OR  FLAG-X = '9'
               DISPLAY 'BAD'
           ELSE
               DISPLAY 'GOOD'
           END-IF
           STOP RUN.
"""


class ClassConditionTests(unittest.TestCase):
    def test_multiline_or_and_not_numeric_accepted_on_pic_x(self):
        report = analyze(CLASS_COND.format(value="12", subject="CODE-X"))
        self.assertEqual(report["unsupported"], [])

    def test_class_test_on_numeric_item_rejected(self):
        report = analyze(CLASS_COND.format(value="12", subject="NUM-9"))
        self.assertIn("CLASS CONDITION", {u["construct"] for u in report["unsupported"]})

    def test_class_test_on_group_of_pic_x(self):
        src = CLASS_COND.replace("       01  FLAG-X PIC X.", "       01  FLAG-X PIC X.\n       01  GRP.\n           05 G1 PIC X.\n           05 G2 PIC X.")
        self.assertEqual(analyze(src.format(value="12", subject="GRP"))["unsupported"], [])
        bad = src.replace("05 G2 PIC X.", "05 G2 PIC 9.")
        self.assertIn("CLASS CONDITION", {u["construct"] for u in analyze(bad.format(value="12", subject="GRP"))["unsupported"]})

    def test_is_numeric_helper(self):
        from twinrun.runtime import is_numeric
        self.assertTrue(is_numeric("04"))
        self.assertFalse(is_numeric("0 "))
        self.assertFalse(is_numeric(""))
        self.assertFalse(is_numeric("+1"))

    def test_prompt_reference_only_mentions_is_numeric_when_used(self):
        from twinrun.engine import runtime_reference
        used = analyze(CLASS_COND.format(value="12", subject="CODE-X"))
        plain = analyze(program("       MAIN-PARA.\n           STOP RUN.\n"))
        self.assertIn("is_numeric", runtime_reference(used))
        from cobol_rt import API_REFERENCE
        self.assertEqual(runtime_reference(plain), API_REFERENCE)

    @unittest.skipUnless(os.environ.get("TWINRUN_INTEGRATION") == "1", "Docker runtime required")
    def test_class_condition_matches_gnucobol(self):
        from tests.test_conformance import COMPILE_RUN
        from twinrun.runner import Sandbox
        from twinrun.runtime import is_numeric
        for value in ("12", "1 ", "A1", "  ", "-1", "00"):
            src = CLASS_COND.format(value=value, subject="CODE-X").replace("FLAG-X = '9'", "FLAG-X = '1'")
            with tempfile.TemporaryDirectory() as directory:
                work = Path(directory)
                work.chmod(0o755)
                (work / "copybooks").mkdir()
                (work / "program.cbl").write_text(src)
                result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
            self.assertEqual(result["status"], "ok", result)
            self.assertEqual(result["stdout"].strip(), "GOOD" if is_numeric(value) else "BAD", value)


REFMOD = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. RMOD.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01  CODE-X PIC X(4) VALUE 'ABCD'.
       01  GRP.
           05 G1 PIC 9.
           05 G2 PIC 999.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE '9' TO CODE-X({start}:{size})
           MOVE 'XY' TO CODE-X(3:2)
           DISPLAY CODE-X
           MOVE '0000' TO GRP
           MOVE '7' TO GRP(2:1)
           DISPLAY GRP
           STOP RUN.
"""


class ReferenceModificationTests(unittest.TestCase):
    def test_in_bounds_refmod_accepted(self):
        self.assertEqual(analyze(REFMOD.format(start=1, size=1))["unsupported"], [])

    def test_out_of_bounds_refmod_rejected(self):
        for start, size in ((0, 1), (4, 2), (1, 0), (5, 1)):
            report = analyze(REFMOD.format(start=start, size=size))
            self.assertIn("REFERENCE MODIFICATION", {u["construct"] for u in report["unsupported"]}, (start, size))

    def test_splice_helper(self):
        from twinrun.runtime import splice
        self.assertEqual(splice("ABCD", 2, 2, "Z"), "AZ D")
        self.assertEqual(splice("ABCD", 1, 1, "XYZ"), "XBCD")
        with self.assertRaises(ValueError):
            splice("ABCD", 4, 2, "Q")

    def test_prompt_note_only_when_refmod_used(self):
        from twinrun.engine import runtime_reference
        from cobol_rt import API_REFERENCE
        self.assertIn("splice(", runtime_reference(analyze(REFMOD.format(start=1, size=1))))
        self.assertEqual(runtime_reference(analyze(program("       MAIN-PARA.\n           STOP RUN.\n"))), API_REFERENCE)

    @unittest.skipUnless(os.environ.get("TWINRUN_INTEGRATION") == "1", "Docker runtime required")
    def test_refmod_semantics_match_gnucobol(self):
        from tests.test_conformance import COMPILE_RUN
        from twinrun.runner import Sandbox
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            work.chmod(0o755)
            (work / "copybooks").mkdir()
            (work / "program.cbl").write_text(REFMOD.format(start=1, size=1))
            result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
        self.assertEqual(result["status"], "ok", result)
        # '9' fills CODE-X(1:1); MOVE pads/truncates like splice().
        self.assertEqual(result["stdout"].split(), ["9BXY", "0700"])


if __name__ == "__main__":
    unittest.main()
