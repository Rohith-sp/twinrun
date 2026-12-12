import unittest
from twinrun.evaluation import summarize_runs


class EvaluationTests(unittest.TestCase):
    def test_failures_are_retained_and_best_worst_median_are_measured(self):
        summary = summarize_runs([
            {"module": "M1", "config": "B0", "status": "ok", "parity_ratio": 1.0},
            {"module": "M1", "config": "B0", "status": "ok", "parity_ratio": 0.5},
            {"module": "M1", "config": "B0", "status": "failed", "error": "quota"},
        ])
        self.assertEqual(summary[0]["runs"], 3)
        self.assertEqual(summary[0]["failures"], 1)
        self.assertEqual(summary[0]["best"], 1.0)
        self.assertEqual(summary[0]["worst"], 0.5)
        self.assertEqual(summary[0]["median"], 0.75)
