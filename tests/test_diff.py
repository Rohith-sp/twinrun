import unittest

from twinrun.diff import compare_records


class CompareRecordsTests(unittest.TestCase):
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
