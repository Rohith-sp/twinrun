import unittest

from twinrun.diff import compare_records, compare_fields


class CompareRecordsTests(unittest.TestCase):
    def test_field_diff_identifies_layout_field(self):
        result = compare_fields(b"001AB\n", b"002AB\n", [
            {"name": "ID", "pic": "9(3)", "offset": 0, "length": 3},
            {"name": "TEXT", "pic": "X(2)", "offset": 3, "length": 2},
        ])
        self.assertEqual(result["differences"][0]["fields"],
                         [{"field": "ID", "expected": "001", "actual": "002"}])

    def test_binary_fixed_records_do_not_split_on_packed_newline_bytes(self):
        result = compare_fields(b"\x00\nA\x00\nB", b"\x00\nA\x00\nC",
                                [{"name": "VALUE", "offset": 0, "length": 3}],
                                record_width=3)
        self.assertEqual(result["total"], 2)
        self.assertEqual(result["differences"][0]["record"], 2)
    def test_reports_record_mismatch_and_missing_record(self):
        result = compare_records(b"ABC\nDEF\n", b"ABC\nXYZ\nEXTRA\n")
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["total"], 3)
        self.assertEqual(
            result["differences"],
            [
                {"record": 2, "expected": "DEF", "actual": "XYZ"},
                {"record": 3, "expected": None, "actual": "EXTRA"},
            ],
        )


if __name__ == "__main__":
    unittest.main()
