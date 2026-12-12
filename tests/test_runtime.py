import unittest
from decimal import Decimal

from twinrun.runtime import assign_decimal
import twinrun.runtime as rt


class DecimalAssignmentTests(unittest.TestCase):
    def test_compare_orders_numbers_and_pads_text(self):
        self.assertEqual(rt.compare(Decimal("2"), Decimal("10")), -1)
        self.assertEqual(rt.compare(Decimal("2"), 2), 0)
        self.assertEqual(rt.compare("A", "A  "), 0)
        self.assertEqual(rt.compare("B", "A"), 1)
    def test_rounds_ties_away_from_zero(self):
        self.assertEqual(assign_decimal(Decimal("0.125"), 3, 2, rounded=True), Decimal("0.13"))
        self.assertEqual(assign_decimal(Decimal("-0.125"), 3, 2, rounded=True), Decimal("-0.13"))

    def test_truncates_towards_zero(self):
        self.assertEqual(assign_decimal(Decimal("-1.239"), 3, 2), Decimal("-1.23"))

    def test_raises_on_size_error(self):
        with self.assertRaises(OverflowError):
            assign_decimal(Decimal("9.995"), 3, 2, rounded=True)

    def test_numeric_move_truncates_high_digits_and_unsigned_drops_sign(self):
        self.assertEqual(rt.move(Decimal("-123.456"), "9(2)V99"), Decimal("23.45"))
        self.assertEqual(rt.move(Decimal("-123.456"), "S9(2)V99"), Decimal("-23.45"))

    def test_text_move_padding_truncation_and_numeric_to_text(self):
        self.assertEqual(rt.move("AB", "X(4)"), "AB  ")
        self.assertEqual(rt.move("ABCDE", "X(3)"), "ABC")
        self.assertEqual(rt.move(Decimal("-12.30"), "X(7)", source_pic="S9(3)V99"), "01230  ")
        with self.assertRaises(ValueError):
            rt.move("12X", "9(3)")

    def test_size_error_preserves_target_and_otherwise_truncates(self):
        target = rt.parse_pic("S9(2)V99")
        self.assertEqual(rt.compute(Decimal("999.995"), target), Decimal("99.99"))
        self.assertEqual(rt.compute(Decimal("999.995"), target, rounded=True), Decimal("0.00"))
        seen = []
        self.assertEqual(rt.compute(Decimal("999.995"), target, current=Decimal("1.23"),
                                    on_size_error=lambda: seen.append(True)), Decimal("1.23"))
        self.assertEqual(seen, [True])

    def test_decimal_arithmetic_is_exact_and_context_independent(self):
        from decimal import localcontext
        with localcontext() as ctx:
            ctx.prec = 2
            self.assertEqual(rt.add(Decimal("12345.67"), Decimal("0.01")), Decimal("12345.68"))
            self.assertEqual(rt.multiply(Decimal("123.45"), Decimal("10")), Decimal("1234.50"))
        self.assertEqual(rt.divide(Decimal(1), Decimal(8)), Decimal("0.125"))
        self.assertEqual(rt.subtract(Decimal(2), Decimal(3)), Decimal(-1))
        with self.assertRaises(ZeroDivisionError):
            rt.divide(Decimal(1), Decimal(0))
        with self.assertRaises((ValueError, TypeError)):
            rt.add(1.2, Decimal(1))

    def test_division_receiver_precision_and_nonterminating_division(self):
        self.assertEqual(rt.divide(1, 3, "9V99"), Decimal(".33"))
        self.assertEqual(rt.divide(-2, 3, "S9V99", rounded=True), Decimal("-.67"))
        with self.assertRaisesRegex(ValueError, "precision"):
            rt.divide(1, 3)

    def test_pic_a_and_unsigned_packed_validation(self):
        self.assertEqual(rt.move("AB", "A(3)"), "AB ")
        with self.assertRaises(ValueError):
            rt.move("A1", "AA")
        with self.assertRaises(ValueError):
            rt.encode_packed(-1, rt.parse_pic("99", "COMP-3"))

    def test_huge_numeric_inputs_fail_before_fraction_or_context_allocation(self):
        values = [Decimal("1e999999999"), Decimal("1e-999999999"), "1e999999999",
                  Decimal((0, (1,) * 5000, 0))]
        for value in values:
            for operation in (lambda: rt.add(value, 1), lambda: rt.compute(value, "99"),
                              lambda: rt.encode_packed(value, "99")):
                with self.subTest(value_type=type(value).__name__), self.assertRaises(ValueError):
                    operation()
        with self.assertRaises(ValueError):
            assign_decimal(Decimal("1e999999999"), 3, 0)

    def test_string_delimiters_pointer_preservation_and_overflow(self):
        result = rt.string(["ALICE   ", " ", "SMITH"], "." * 15,
                           delimiters=[" ", None, None], pointer=2)
        self.assertEqual((result.value, result.pointer, result.overflow), (".ALICE SMITH...", 13, False))
        events = []
        result = rt.string(["ABCDE"], "----", pointer=2, on_overflow=lambda: events.append(True))
        self.assertEqual((result.value, result.pointer, result.overflow), ("-ABC", 5, True))
        self.assertEqual(events, [True])
        result = rt.string(["A"], "----", pointer=0)
        self.assertEqual((result.value, result.pointer, result.overflow), ("----", 0, True))

    def test_unstring_all_delimiter_counts_pointer_and_unchanged_targets(self):
        result = rt.unstring("A,,,BC,D", ["X(3)", "XX", "X"], delimiter=",", all_delimiter=True)
        self.assertEqual(result.values, ("A  ", "BC", "D"))
        self.assertEqual(result.counts, (1, 2, 1))
        self.assertEqual((result.pointer, result.tally, result.overflow), (9, 3, False))
        result = rt.unstring("A,B,C", ["XX", "XX"], delimiter=",")
        self.assertEqual((result.values, result.pointer, result.overflow), (("A ", "B "), 5, True))
        result = rt.unstring("A", ["XX", "XX"], delimiter=",", current=["ZZ", "YY"])
        self.assertEqual(result.values, ("A ", "YY"))
        self.assertEqual(result.tally, 1)

    def test_string_and_unstring_reject_invalid_operands(self):
        for operation in (
            lambda: rt.string(["A"], "XX", delimiters=[""]),
            lambda: rt.string(["A"], "XX", pointer=1.5),
            lambda: rt.unstring("A", ["XX"], delimiter=""),
            lambda: rt.unstring("A", ["99"], delimiter=","),
        ):
            with self.subTest(operation=operation), self.assertRaises((ValueError, TypeError)):
                operation()

    def test_fixed_signed_edited_move(self):
        self.assertEqual(rt.move(Decimal("-1.25"), "+999.99"), "-001.25")
        self.assertEqual(rt.move(Decimal("1.259"), "+999.99"), "+001.25")
        with self.assertRaises(ValueError):
            rt.parse_pic("ZZZ.99")

    def test_display_numeric_includes_implied_point_and_explicit_sign(self):
        self.assertEqual(rt.display(Decimal(".13"), "9V99"), "0.13")
        self.assertEqual(rt.display(Decimal(".13"), "S9(3)V99"), "+000.13")
        self.assertEqual(rt.display(Decimal("-.13"), "S9(3)V99"), "-000.13")
        self.assertEqual(rt.display(Decimal("0"), "S9(3)V99"), "+000.00")
        self.assertEqual(rt.display(12, "999"), "012")
        self.assertEqual(rt.display(Decimal("-12.345"), rt.parse_pic("S999V99", "COMP-3")), "-012.34")
        # DISPLAY and physical record bytes are deliberately different APIs.
        codec = rt.RecordCodec([{"name": "N", "pic": "9V99", "offset": 0, "length": 3}])
        self.assertEqual(codec.encode({"N": Decimal(".13")}), b"013")

    def test_display_text_edited_and_numeric_validation(self):
        self.assertEqual(rt.display("AB", "XXXX"), "AB  ")
        self.assertEqual(rt.display("ABCDE", "XXX"), "ABC")
        self.assertEqual(rt.display(Decimal("-1.25"), "+999.99"), "-001.25")
        self.assertEqual(rt.display(Decimal("1234.56"), "99V99"), "34.56")
        with self.assertRaises((ValueError, TypeError)):
            rt.display(0.13, "9V99")
        with self.assertRaises(ValueError):
            rt.display(Decimal("1e999999999"), "9V99")


class DisplayOracleTests(unittest.TestCase):
    @unittest.skipUnless(__import__("os").environ.get("TWINRUN_INTEGRATION") == "1",
                         "set TWINRUN_INTEGRATION=1; Docker runtime required")
    def test_display_matches_self_written_gnucobol_fixture(self):
        import tempfile
        from pathlib import Path
        from twinrun.runner import Sandbox

        source = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. DISPLAY-CHECK.
       DATA DIVISION.
       WORKING-STORAGE SECTION.
       01 U PIC 9V99 VALUE 0.13.
       01 P PIC S9(3)V99 VALUE 0.13.
       01 N PIC S9(3)V99 VALUE -0.13.
       01 Z PIC S9(3)V99 VALUE 0.
       01 I PIC 999 VALUE 12.
       01 K PIC S999V99 COMP-3 VALUE -12.34.
       01 T PIC X(4) VALUE 'AB'.
       01 E PIC +999.99.
       PROCEDURE DIVISION.
           MOVE -1.25 TO E
           DISPLAY U
           DISPLAY P
           DISPLAY N
           DISPLAY Z
           DISPLAY I
           DISPLAY K
           DISPLAY T
           DISPLAY E
           STOP RUN.
"""
        command = ("import subprocess; "
                   "subprocess.run(['cobc','-x','-fixed','program.cbl','-o','oracle'],check=True); "
                   "subprocess.run(['./oracle'],check=True)")
        with tempfile.TemporaryDirectory(prefix="display-", dir="/tmp/opencode") as directory:
            work = Path(directory)
            work.chmod(0o755)
            (work / "program.cbl").write_text(source)
            result = Sandbox().run(work, ["python", "-c", command])
        self.assertEqual(result["status"], "ok", result)
        # Independent fixed expectations first, then compare the helper.
        expected = ["0.13", "+000.13", "-000.13", "+000.00", "012", "-012.34", "AB  ", "-001.25"]
        self.assertEqual(result["stdout"].splitlines(), expected)
        cases = [
            (Decimal(".13"), "9V99"), (Decimal(".13"), "S9(3)V99"),
            (Decimal("-.13"), "S9(3)V99"), (Decimal(0), "S9(3)V99"),
            (12, "999"), (Decimal("-12.34"), rt.parse_pic("S999V99", "COMP-3")),
            ("AB", "X(4)"), (Decimal("-1.25"), "+999.99"),
        ]
        self.assertEqual([rt.display(value, pic) for value, pic in cases], expected)
