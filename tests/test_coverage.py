import unittest

from twinrun.coverage import cobol_coverage, differing_fields, merge_hits, suspects

ANALYSIS = {
    "source_map": [{"file": "<source>", "line": n} for n in range(1, 21)],
    "paragraphs": [{"name": "READ-IN", "line": 1}, {"name": "CALC", "line": 5}, {"name": "ERR", "line": 10}],
    "ast": [
        {"verb": "READ", "line": 2, "paragraph": "READ-IN", "reads": [], "writes": ["IN-AMT"]},
        {"verb": "COMPUTE", "line": 6, "paragraph": "CALC", "reads": ["IN-AMT"], "writes": ["WS-FEE"]},
        {"verb": "IF", "line": 7, "paragraph": "CALC", "reads": ["IN-AMT"], "writes": []},
        {"verb": "MOVE", "line": 8, "paragraph": "CALC", "reads": ["WS-FEE"], "writes": ["OUT-FEE"]},
        {"verb": "END-IF", "line": 9, "paragraph": "CALC", "reads": [], "writes": []},
        {"verb": "DISPLAY", "line": 11, "paragraph": "ERR", "reads": [], "writes": []},
    ],
}


class CoverageTests(unittest.TestCase):
    def test_coverage_is_measured_on_cobol_trace_lines(self):
        hits = merge_hits({"hits": {"module.cbl:2": 3, "module.cbl:6": 3}}, {"hits": {"module.cbl:7": 1}})
        result = cobol_coverage(ANALYSIS, hits)
        self.assertEqual((result["covered"], result["total"]), (3, 5))  # END-IF is not executable
        self.assertEqual(result["paragraphs"]["CALC"]["covered"], 2)
        self.assertEqual(result["paragraphs"]["CALC"]["uncovered"][0]["source_line"], "module.cbl:8")
        self.assertFalse(result["paragraphs"]["ERR"]["reached"])

    def test_suspects_follow_data_flow_backwards(self):
        result = suspects(ANALYSIS, {"OUT-FEE"})
        self.assertEqual(result["direct"], ["CALC"])
        self.assertEqual(result["upstream"], ["READ-IN"])
        self.assertNotIn("ERR", result["direct"] + result["upstream"])

    def test_differences_without_field_detail_are_unattributed(self):
        fields, unknown = differing_fields({"outputs": {"stdout": {"differences": [{"record": 1}]}},
                                            "oracle_status": "ok", "python_status": "ok"})
        self.assertEqual(fields, set())
        self.assertTrue(unknown)
        fields, unknown = differing_fields({"outputs": {"out.dat": {"differences": [
            {"record": 1, "fields": [{"field": "OUT-FEE"}]}]}}, "oracle_status": "ok", "python_status": "ok"})
        self.assertEqual((fields, unknown), ({"OUT-FEE"}, False))
