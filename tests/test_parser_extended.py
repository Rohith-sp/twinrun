import tempfile
import unittest
from pathlib import Path

from twinrun.analyze import analyze


def program(data="", body="           STOP RUN.", extra=""):
    return ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. TESTER.\n"
            + extra + "       DATA DIVISION.\n       WORKING-STORAGE SECTION.\n"
            + data + "       PROCEDURE DIVISION.\n       MAIN-PARA.\n" + body + "\n")


class ParserExtendedTests(unittest.TestCase):
    def test_layout_paragraph_sources_reads_writes_and_hazards(self):
        source = program(
            "       01 RECORD-A.\n           05 AMOUNT PIC S9(3)V99 COMP-3.\n"
            "           05 SHORT-TEXT PIC X(3).\n           05 LONG-TEXT PIC X(8).\n",
            "           MOVE LONG-TEXT TO SHORT-TEXT.\n"
            "           COMPUTE AMOUNT ROUNDED = AMOUNT * 0.025.\n"
            "           PERFORM FINISH.\n       FINISH.\n           STOP RUN.")
        report = analyze(source)
        fields = {d["name"]: d for d in report["data"]}
        self.assertEqual((fields["AMOUNT"]["offset"], fields["AMOUNT"]["length"]), (0, 3))
        self.assertEqual(fields["SHORT-TEXT"]["offset"], 3)
        main = report["paragraphs"][0]
        self.assertEqual(main["start"], main["line"])
        self.assertIn("COMPUTE AMOUNT", main["source"])
        self.assertEqual(main["end"] + 1, report["paragraphs"][1]["start"])
        self.assertEqual(main["reads"], ["AMOUNT", "LONG-TEXT"])
        self.assertEqual(main["writes"], ["AMOUNT", "SHORT-TEXT"])
        self.assertTrue({"PACKED", "SIGN", "TRUNC", "SIZE_ERROR", "ROUNDED"}
                        <= {h["class"] for h in report["hazards"]})
        for hazard in report["hazards"]:
            self.assertTrue({"kind", "line", "class", "paragraph", "reason"} <= hazard.keys())

    def test_copy_expansion_dict_directory_and_nested(self):
        source = program("           COPY OUTER.\n")
        books = {"OUTER": "           COPY INNER.\n", "INNER": "       01 CODE PIC X(4).\n"}
        report = analyze(source, books)
        self.assertIn("01 CODE", report["expanded_source"])
        self.assertEqual(report["data"][0]["length"], 4)
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "outer.cpy").write_text(books["INNER"])
            self.assertEqual(analyze(source, Path(directory))["data"][0]["name"], "CODE")

    def test_missing_cyclic_and_unsafe_copybooks_fail_specifically(self):
        for books, name in [(None, "MISSING"), ({"LOOP": "           COPY LOOP."}, "LOOP")]:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, r"copybook|COPY"):
                analyze(program(f"           COPY {name}.\n"), books)
        with self.assertRaisesRegex(ValueError, "COPY"):
            analyze(program("           COPY '../secret'.\n"), Path("."))

    def test_unknown_verbs_and_unsupported_variants_fail_closed(self):
        report = analyze(program("       01 N PIC 9.\n",
                                 "           FROBNICATE N.\n"
                                 "           MOVE CORRESPONDING N TO N.\n"
                                 "           GO TO MAIN-PARA.\n           STOP RUN."))
        self.assertTrue({"FROBNICATE", "MOVE CORRESPONDING", "GO"} <=
                        {u["construct"] for u in report["unsupported"]})
        self.assertTrue(all(u["paragraph"] == "MAIN-PARA" for u in report["unsupported"]))

    def test_comments_strings_not_executable_and_multiline_data(self):
        report = analyze(program(
            "       01 AMOUNT\n           PIC 9(4)V99.\n"
            "      *01 HIDDEN PIC 9.\n",
            '           DISPLAY "CALL ROUNDED EXEC".\n           STOP RUN.'))
        self.assertEqual([d["name"] for d in report["data"]], ["AMOUNT"])
        self.assertEqual(report["unsupported"], [])
        self.assertNotIn("ROUNDED", [h["class"] for h in report["hazards"]])

    def test_fixed_occurs_and_level_88_and_redefines_are_explicit(self):
        report = analyze(program(
            "       01 ITEMS.\n           05 CODE PIC X(2) OCCURS 3 TIMES.\n"
            "       01 FLAG PIC X.\n           88 DONE VALUE 'Y'.\n"
            "       01 ALIAS REDEFINES FLAG PIC 9.\n"))
        data = {d["name"]: d for d in report["data"]}
        self.assertEqual(data["CODE"]["length"], 6)
        self.assertEqual(data["CODE"]["occurs"], 3)
        self.assertEqual(data["FLAG"]["offset"], 6)
        self.assertEqual(data["ALIAS"]["offset"], data["FLAG"]["offset"])
        self.assertEqual(data["ALIAS"]["redefines"], "FLAG")
        self.assertIn("REDEFINES", [h["class"] for h in report["hazards"]])
        self.assertEqual(report["conditions"][0]["name"], "DONE")

    def test_inline_perform_not_a_call_and_fallthrough_is_recorded(self):
        report = analyze(program(body="           PERFORM 3 TIMES\n"
                                 "               DISPLAY 'X'\n           END-PERFORM.\n"
                                 "       NEXT-PARA.\n           GOBACK."))
        self.assertEqual(report["calls"], [])
        self.assertEqual(report["fallthrough"][0]["to"], "NEXT-PARA")

    def test_continuation_and_native_binary_are_not_claimed_supported(self):
        report = analyze(program("       01 BINARY-N PIC 9(4) COMP-5.\n",
                                 "           DISPLAY 'ABC'\n      -    'DEF'.\n           STOP RUN."))
        self.assertTrue({"COMP-5", "CONTINUATION"} <= {u["construct"] for u in report["unsupported"]})

    def test_known_verb_with_unknown_operands_does_not_pass_as_supported(self):
        report = analyze(program("       01 N PIC 9.\n",
                                 "           MOVE N TO TYPO.\n"
                                 "           COMPUTE N = N ** 2.\n"
                                 "           IF N = 1 OR OR N = 2\n"
                                 "               DISPLAY N\n           END-IF."))
        self.assertFalse(report["paragraphs"][0]["supported"])
        self.assertIn("UNRESOLVED DATA NAME", [u["construct"] for u in report["unsupported"]])
        self.assertIn("IF SYNTAX", [u["construct"] for u in report["unsupported"]])

    def test_multiple_statements_and_error_clause_have_correct_write_sets(self):
        report = analyze(program("       01 N PIC 99.\n       01 FLAG PIC X.\n",
                                 "           COMPUTE N = N + 1 ON SIZE ERROR\n"
                                 "               MOVE 'Y' TO FLAG\n"
                                 "           END-COMPUTE.\n"
                                 "           IF N > 1 MOVE 'N' TO FLAG END-IF.\n"
                                 "           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(report["paragraphs"][0]["writes"], ["FLAG", "N"])

    def test_read_resolves_fd_record_and_file_status(self):
        source = ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. FILETEST.\n"
                  "       ENVIRONMENT DIVISION.\n       INPUT-OUTPUT SECTION.\n"
                  "       FILE-CONTROL.\n"
                  "           SELECT INFILE ASSIGN TO 'in.dat'\n"
                  "               ORGANIZATION IS SEQUENTIAL\n"
                  "               FILE STATUS IS FS.\n"
                  "       DATA DIVISION.\n       FILE SECTION.\n"
                  "       FD INFILE.\n       01 INREC.\n           05 CODE PIC X(3).\n"
                  "       WORKING-STORAGE SECTION.\n       01 FS PIC XX.\n"
                  "       PROCEDURE DIVISION.\n       MAIN.\n"
                  "           OPEN INPUT INFILE.\n           READ INFILE\n"
                  "               AT END DISPLAY 'END'\n           END-READ.\n"
                  "           CLOSE INFILE.\n           STOP RUN.\n")
        report = analyze(source)
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(report["files"][0]["assign"], "'in.dat'")
        self.assertTrue({"CODE", "INREC", "FS"} <= set(report["paragraphs"][0]["writes"]))

    def test_unbalanced_control_flow_is_not_supported(self):
        report = analyze(program("       01 N PIC 9.\n",
                                 "           IF N = 1\n               DISPLAY N\n           STOP RUN."))
        # A terminating period closes implicit scopes in COBOL, so this is valid.
        self.assertEqual(report["unsupported"], [])
        bad = analyze(program("       01 N PIC 9.\n", "           END-IF.\n           STOP RUN."))
        self.assertIn("UNMATCHED END-IF", [u["construct"] for u in bad["unsupported"]])

    def test_group_operations_and_conditions_resolve_actual_storage(self):
        report = analyze(program(
            "       01 REC.\n           05 FIELD-A PIC XX.\n           05 FLAG PIC X.\n"
            "               88 DONE VALUE 'Y'.\n",
            "           INITIALIZE REC.\n           IF DONE\n"
            "               DISPLAY REC\n           END-IF.\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertTrue({"REC", "FIELD-A", "FLAG"} <= set(report["paragraphs"][0]["writes"]))
        self.assertIn("FLAG", report["paragraphs"][0]["reads"])

    def test_literal_move_and_arithmetic_have_truncation_hazards(self):
        report = analyze(program("       01 N PIC 99.\n       01 T PIC XX.\n",
                                 "           MOVE 1234 TO N.\n"
                                 "           MOVE 'ABCDE' TO T.\n"
                                 "           COMPUTE N = N / 3.\n           STOP RUN."))
        truncations = [h for h in report["hazards"] if h["class"] == "TRUNC"]
        self.assertEqual(len(truncations), 3)

    def test_unsupported_level88_expression_and_continued_label(self):
        report = analyze(program("       01 FLAG PIC X.\n"
                                 "           88 DONE VALUE 'Y' GARBAGE.\n",
                                 "      -BAD-LABEL.\n           STOP RUN."))
        self.assertTrue({"88 CONDITION", "CONTINUATION"} <= {u["construct"] for u in report["unsupported"]})

    def test_arbitrary_pre_data_syntax_cannot_disappear(self):
        source = program(extra="           EXEC SOMETHING.\n")
        report = analyze(source)
        self.assertIn("DECLARATIVE SYNTAX", [u["construct"] for u in report["unsupported"]])
        self.assertFalse(report["paragraphs"][0]["supported"])

    def test_evaluate_subjects_conditions_ranges_and_other_are_recognized(self):
        report = analyze(program("       01 N PIC 99.\n       01 FLAG PIC X.\n",
                                 "           EVALUATE N ALSO FLAG\n"
                                 "               WHEN 1 THRU 5 ALSO 'Y'\n"
                                 "                   DISPLAY N\n"
                                 "               WHEN OTHER\n"
                                 "                   CONTINUE\n           END-EVALUATE.\n"
                                 "           EVALUATE TRUE\n               WHEN N > 5\n"
                                 "                   MOVE 'N' TO FLAG\n"
                                 "           END-EVALUATE.\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(len([n for n in report["ast"] if n["verb"] == "EVALUATE"]), 2)
        self.assertTrue({"N", "FLAG"} <= set(report["paragraphs"][0]["reads"]))

    def test_basic_string_unstring_multiline_operands_and_error_branches(self):
        report = analyze(program("       01 FIRST-TEXT PIC X(8).\n       01 LAST-TEXT PIC X(8).\n"
                                 "       01 FULL-TEXT PIC X(24).\n       01 PTR PIC 99.\n",
                                 "           STRING FIRST-TEXT DELIMITED BY SPACE\n"
                                 "               ' ' LAST-TEXT DELIMITED BY SIZE\n"
                                 "               INTO FULL-TEXT WITH POINTER PTR\n"
                                 "               ON OVERFLOW DISPLAY 'FULL'\n"
                                 "           END-STRING.\n"
                                 "           UNSTRING FULL-TEXT DELIMITED BY ALL SPACE\n"
                                 "               INTO FIRST-TEXT LAST-TEXT\n"
                                 "           END-UNSTRING.\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        string = next(n for n in report["ast"] if n["verb"] == "STRING")
        self.assertEqual(string["writes"], ["FULL-TEXT", "PTR"])
        self.assertEqual(string["reads"], ["FIRST-TEXT", "FULL-TEXT", "LAST-TEXT", "PTR"])
        unstring = next(n for n in report["ast"] if n["verb"] == "UNSTRING")
        self.assertEqual(unstring["writes"], ["FIRST-TEXT", "LAST-TEXT"])
        self.assertIn("STRING", [h["class"] for h in report["hazards"]])

    def test_fixed_group_occurs_and_subscripts_keep_layout_and_references(self):
        report = analyze(program(
            "       01 TABLE-REC.\n           05 ENTRY-REC OCCURS 3 TIMES.\n"
            "               10 CODE PIC XX.\n               10 AMOUNT PIC 999.\n"
            "       01 IDX PIC 9.\n",
            "           MOVE 'AB' TO CODE (2).\n"
            "           ADD 1 TO AMOUNT (IDX).\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        fields = {d["name"]: d for d in report["data"]}
        self.assertEqual(fields["IDX"]["offset"], 15)
        self.assertEqual(fields["AMOUNT"]["dimensions"], [{"count": 3, "stride": 5}])
        self.assertTrue({"AMOUNT", "IDX"} <= set(report["paragraphs"][0]["reads"]))

    def test_redefines_overlay_does_not_shift_following_storage(self):
        report = analyze(program("       01 RAW-TEXT PIC X(4).\n"
                                 "       01 RAW-NUM REDEFINES RAW-TEXT PIC 9(4).\n"
                                 "       01 NEXT-FIELD PIC XX.\n",
                                 "           MOVE '1234' TO RAW-TEXT.\n"
                                 "           DISPLAY RAW-NUM.\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual([d["offset"] for d in report["data"]], [0, 0, 4])
        self.assertIn("RAW-NUM", report["paragraphs"][0]["writes"])
        self.assertIn("REDEFINES", [h["class"] for h in report["hazards"]])

    def test_malformed_evaluate_and_unsupported_string_forms_stay_blocked(self):
        for body in ("           WHEN OTHER.\n",
                     "           EVALUATE N\n               WHEN 1 ALSO 2\n"
                     "                   CONTINUE\n           END-EVALUATE.\n",
                     "           STRING N DELIMITED BY SIZE INTO N GARBAGE.\n"):
            with self.subTest(body=body):
                self.assertTrue(analyze(program("       01 N PIC 9.\n", body))["unsupported"])

    def test_line_sequential_select_and_rebased_input_layouts(self):
        source = ("       IDENTIFICATION DIVISION.\n       PROGRAM-ID. FILES.\n"
                  "       ENVIRONMENT DIVISION.\n       INPUT-OUTPUT SECTION.\n"
                  "       FILE-CONTROL.\n"
                  "           SELECT SOURCE-FILE ASSIGN TO 'input.dat'\n"
                  "               ORGANIZATION IS LINE SEQUENTIAL.\n"
                  "           SELECT TARGET-FILE ASSIGN TO 'output.dat'\n"
                  "               ORGANIZATION IS LINE SEQUENTIAL.\n"
                  "       DATA DIVISION.\n       FILE SECTION.\n"
                  "       FD SOURCE-FILE.\n       01 SOURCE-REC.\n"
                  "           05 CODE PIC XX.\n           05 AMOUNT PIC 999.\n"
                  "       FD TARGET-FILE.\n       01 TARGET-REC PIC X(5).\n"
                  "       PROCEDURE DIVISION.\n       MAIN.\n"
                  "           OPEN INPUT SOURCE-FILE OUTPUT TARGET-FILE.\n"
                  "           READ SOURCE-FILE AT END GOBACK END-READ.\n"
                  "           WRITE TARGET-REC FROM SOURCE-REC.\n           STOP RUN.")
        report = analyze(source)
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(report["files"][0]["organization"], "LINE SEQUENTIAL")
        self.assertEqual([d["offset"] for d in report["input_layouts"]["input.dat"]], [0, 2])
        self.assertNotIn("output.dat", report["input_layouts"])

    def test_compound_conditions_hyphenated_keywords_and_special_register(self):
        report = analyze(program("       01 IN-SIGN PIC X.\n       01 N PIC 999.\n",
                                 "           MOVE '-' TO IN-SIGN.\n"
                                 "           IF N > 1 AND < 9 OR IN-SIGN = '-'\n"
                                 "               MOVE 1 TO RETURN-CODE\n"
                                 "           END-IF.\n"
                                 "           PERFORM FINISH UNTIL N > 9.\n"
                                 "       FINISH.\n           ADD 1 TO N.\n           GOBACK."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(report["calls"][0]["to"], "FINISH")

    def test_explicit_signed_fixed_decimal_edited_picture_is_recognized(self):
        report = analyze(program("       01 OUT-AMOUNT PIC +999.99.\n",
                                 "           MOVE -1.25 TO OUT-AMOUNT.\n           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual((report["data"][0]["length"], report["data"][0]["scale"]), (7, 2))

    def test_level88_ranges_preserve_literal_case(self):
        report = analyze(program("       01 LETTER-CODE PIC X.\n"
                                 "           88 LOWERCASE VALUE 'a' THRU 'z'.\n",
                                 "           IF LOWERCASE DISPLAY LETTER-CODE END-IF.\n"
                                 "           STOP RUN."))
        self.assertEqual(report["unsupported"], [])
        self.assertEqual(report["conditions"][0]["value"], "VALUE 'a' THRU 'z'")
