import unittest

from twinrun.analyze import analyze


class AnalyzeTests(unittest.TestCase):
    def test_identifies_paragraph_and_rounding_hazard_with_line(self):
        source = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. SAMPLE.
       PROCEDURE DIVISION.
       CALCULATE-FEE.
           COMPUTE FEE ROUNDED = AMOUNT * 0.025.
           STOP RUN.
"""
        report = analyze(source)
        self.assertEqual([(p["name"], p["line"]) for p in report["paragraphs"]], [("CALCULATE-FEE", 4)])
        self.assertIn(("ROUNDED", 5), [(h["kind"], h["line"]) for h in report["hazards"]])

    def test_bare_exit_is_supported_but_exit_program_is_not(self):
        head = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. SAMPLE.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 X PIC 9.
       PROCEDURE DIVISION.
       MAIN-PARA.
           MOVE 1 TO X.
           PERFORM DONE-PARA.
           STOP RUN.
       DONE-PARA.
"""
        ok = analyze(head + "           EXIT.\n")
        self.assertEqual(ok["unsupported"], [])
        bad = analyze(head + "           EXIT PROGRAM.\n")
        self.assertIn("EXIT SYNTAX", [u["construct"] for u in bad["unsupported"]])

    def test_rejects_non_cobol(self):
        with self.assertRaises(ValueError):
            analyze("not cobol")

    def test_detects_perform_edges_and_unsupported_verbs(self):
        source = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. SAMPLE.
       PROCEDURE DIVISION.
       MAIN-PARA.
           PERFORM NEXT-PARA.
           EXEC SQL SELECT X END-EXEC.
       NEXT-PARA.
           STOP RUN.
"""
        report = analyze(source)
        self.assertEqual(report["calls"], [{"from": "MAIN-PARA", "to": "NEXT-PARA", "line": 5}])
        self.assertIn(("EXEC", 6), [(u["construct"], u["line"]) for u in report["unsupported"]])
