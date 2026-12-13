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


OVERLAY_DATA = """       01  B4 PIC 9(4) BINARY.
       01  A4 REDEFINES B4.
           05  L PIC X.
           05  R PIC X.
       01  O3 PIC 999 VALUE 0.
"""
OVERLAY_BODY = """       MAIN-PARA.
           MOVE 0 TO B4
           MOVE 'A' TO R
           MOVE B4 TO O3
           DISPLAY O3
           STOP RUN.
"""


class BinaryUsageTests(unittest.TestCase):
    def test_binary_and_comp_are_accepted_with_gnucobol_sizes(self):
        from twinrun.runtime import parse_pic
        sizes = {("9", "BINARY"): 1, ("99", "COMP"): 1, ("9(4)", "BINARY"): 2, ("S9(9)", "COMP"): 4,
                 ("9(5)", "BINARY"): 4, ("9(10)", "BINARY"): 8}
        for (picture, usage), size in sizes.items():
            self.assertEqual(parse_pic(picture, usage).length, size, (picture, usage))
        with self.assertRaises(ValueError):
            parse_pic("9(19)", "BINARY")
        with self.assertRaises(ValueError):
            parse_pic("X(2)", "BINARY")

    def test_comp5_and_comp1_stay_rejected(self):
        for usage in ("COMP-5", "COMP-1"):
            data = f"       01  N PIC 9(4) {usage}.\n"
            report = analyze(program("       MAIN-PARA.\n           STOP RUN.\n", data=data))
            self.assertTrue(report["unsupported"], usage)

    def test_binary_inside_a_file_record_is_rejected(self):
        source = READ_INTO.replace("01  IN-REC PIC X(4).", "01  IN-REC PIC 9(4) BINARY.")
        self.assertIn("BINARY", {u["construct"] for u in analyze(source)["unsupported"]})


class GroupOverlayTests(unittest.TestCase):
    def test_pic_x_members_over_unsigned_binary_are_accepted(self):
        report = analyze(program(OVERLAY_BODY, data=OVERLAY_DATA))
        self.assertEqual(report["unsupported"], [])
        base = next(d for d in report["data"] if d["name"] == "B4")
        self.assertTrue(base["overlay_bytes"])

    def test_wrong_span_is_rejected(self):
        data = OVERLAY_DATA.replace("05  R PIC X.", "05  R PIC XX.")
        report = analyze(program(OVERLAY_BODY, data=data))
        self.assertIn("GROUP REDEFINES", {u["construct"] for u in report["unsupported"]})

    def test_signed_binary_base_is_rejected(self):
        data = OVERLAY_DATA.replace("PIC 9(4) BINARY", "PIC S9(4) BINARY")
        report = analyze(program(OVERLAY_BODY, data=data))
        self.assertIn("GROUP REDEFINES", {u["construct"] for u in report["unsupported"]})

    def test_numeric_member_or_display_base_is_rejected(self):
        for data in (OVERLAY_DATA.replace("05  R PIC X.", "05  R PIC 9."),
                     OVERLAY_DATA.replace("PIC 9(4) BINARY", "PIC X(2)")):
            report = analyze(program(OVERLAY_BODY, data=data))
            self.assertIn("GROUP REDEFINES", {u["construct"] for u in report["unsupported"]}, data)

    def test_referencing_the_overlay_group_itself_is_rejected(self):
        data = OVERLAY_DATA + "       01  W PIC XX.\n"
        for statement in ("MOVE 'AB' TO A4", "MOVE A4 TO W", "DISPLAY A4"):
            body = f"       MAIN-PARA.\n           {statement}\n           STOP RUN.\n"
            report = analyze(program(body, data=data))
            self.assertIn("GROUP OVERLAY REFERENCE", {u["construct"] for u in report["unsupported"]}, statement)

    def test_overlay_note_only_when_used(self):
        from twinrun.engine import runtime_reference
        self.assertIn("binary_poke", runtime_reference(analyze(program(OVERLAY_BODY, data=OVERLAY_DATA))))
        plain = program("       MAIN-PARA.\n           STOP RUN.\n", data="       01  N PIC 9(4) BINARY.\n")
        self.assertNotIn("binary_poke", runtime_reference(analyze(plain)))


class BinaryOverlayHelperTests(unittest.TestCase):
    def test_helpers_match_gnucobol_probe(self):
        from decimal import Decimal
        from twinrun.runtime import binary_peek, binary_poke
        # GnuCOBOL 3.1.2: MOVE 0 TO B4, member write, MOVE B4 TO PIC 999.
        self.assertEqual(binary_poke(0, "9(4)", 1, "5") % 1000, 53)
        self.assertEqual(binary_poke(0, "9(4)", 1, "A") % 1000, 65)
        self.assertEqual(binary_poke(0, "9(4)", 0, "A") % 1000, 640)
        self.assertEqual(binary_poke(0, "9(4)", 0, "A"), Decimal(16640))
        value = binary_poke(binary_poke(0, "9(4)", 0, "a"), "9(4)", 1, "b")
        self.assertEqual(value, Decimal(24930))
        self.assertEqual((binary_peek(value, "9(4)", 0, 1), binary_peek(value, "9(4)", 1, 1)), ("a", "b"))
        self.assertEqual(binary_peek(123, "9(4)", 1, 1), "{")

    def test_helpers_reject_unsafe_use(self):
        from twinrun.runtime import binary_peek, binary_poke
        for call in (lambda: binary_poke(0, "S9(4)", 0, "A"), lambda: binary_poke(0, "9(4)", 2, "A"),
                     lambda: binary_peek(0, "X(2)", 0, 1), lambda: binary_peek(-1, "9(4)", 0, 1)):
            with self.assertRaises(ValueError):
                call()


@unittest.skipUnless(os.environ.get("TWINRUN_INTEGRATION") == "1", "needs Docker runtime image")
class BinaryGnuCobolConformance(unittest.TestCase):
    def test_overlay_sequence_matches_helpers(self):
        from tests.test_conformance import COMPILE_RUN
        from twinrun.runner import Sandbox
        from twinrun.runtime import binary_poke
        body = ("       MAIN-PARA.\n           MOVE 0 TO B4\n           MOVE '5' TO R\n           MOVE B4 TO O3\n"
                "           DISPLAY O3\n           MOVE 0 TO B4\n           MOVE 'A' TO L\n           MOVE B4 TO O3\n"
                "           DISPLAY O3\n           MOVE 12345 TO B4\n           DISPLAY B4\n           STOP RUN.\n")
        source = program(body, data=OVERLAY_DATA)
        self.assertEqual(analyze(source)["unsupported"], [])
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            work.chmod(0o755)
            (work / "copybooks").mkdir()
            (work / "program.cbl").write_text(source)
            result = Sandbox().run(work, ["python", "-c", COMPILE_RUN])
        self.assertEqual(result["status"], "ok", result)
        got = result["stdout"].split()
        expected = [f"{int(binary_poke(0, '9(4)', 1, '5')) % 1000:03d}",
                    f"{int(binary_poke(0, '9(4)', 0, 'A')) % 1000:03d}", "2345"]
        self.assertEqual(got, expected)
