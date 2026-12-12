import unittest
from twinrun.evaluation import summarize_runs, hazard_detection, run_metrics


class EvaluationTests(unittest.TestCase):
    def test_hazard_detection_matches_class_and_overlapping_lines(self):
        analysis = {"hazards": [{"kind": "ROUNDED", "line": 70}, {"kind": "DATE", "line": 85}]}
        planted = {"hazards": [{"class": "ROUNDED", "line_start": 68, "line_end": 71},
                               {"class": "SIGN", "line_start": 64, "line_end": 66}]}
        result = hazard_detection(analysis, planted)
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["recall"], 0.5)
        self.assertEqual(result["detected"], 2)

    def test_hazard_detection_uses_source_map_for_unexpanded_coordinates(self):
        analysis = {"hazards": [{"kind": "ROUNDED", "line": 8}], "source_map": [
            {"file": "<source>", "line": 1}, {"file": "<source>", "line": 2},
            {"file": "<source>", "line": 3}, {"file": "<source>", "line": 4},
            {"file": "<source>", "line": 5}, {"file": "<source>", "line": 6},
            {"file": "<source>", "line": 7}, {"file": "<source>", "line": 8},
        ]}
        planted = {"hazards": [{"class": "ROUNDED", "line_start": 8, "line_end": 8}]}
        self.assertEqual(hazard_detection(analysis, planted, analysis["source_map"])["matched"], 1)

    def test_run_metrics_aggregates_mutation_coverage_ledger_and_review(self):
        result = {"functions": [
            {"trust": "PARTIAL", "sensitive": True, "branch_coverage": 0.5,
             "mutants": {"killed": 2, "total": 4}},
            {"trust": "TESTED", "sensitive": False, "branch_coverage": 1.0,
             "mutants": {"killed": 1, "total": 1}},
        ]}
        coverage = {"files": {"program.py": {"executed_branches": [[1, 2], [3, 4]],
                                             "missing_branches": [[5, 6]]}}}
        ledger = [
            {"stage": "translate", "status": "ok", "input_tokens": 10, "output_tokens": 5,
             "cost_usd": 0.01, "timestamp": "2026-01-01T00:00:00+00:00"},
            {"stage": "repair", "status": "rejected", "timestamp": "2026-01-01T00:00:01+00:00"},
            {"stage": "repair", "status": "ok", "timestamp": "2026-01-01T00:00:02+00:00"},
            {"stage": "review", "status": "edit", "timestamp": "2026-01-01T00:00:03+00:00"},
        ]
        metrics = run_metrics(result, coverage, ledger)
        self.assertEqual(metrics["mutation_killed"], 3)
        self.assertEqual(metrics["mutation_total"], 5)
        self.assertAlmostEqual(metrics["mutation_score"], 0.6)
        self.assertAlmostEqual(metrics["branch_coverage"], 2 / 3)
        self.assertEqual(metrics["repair_attempts"], 2)
        self.assertEqual(metrics["manual_edits"], 1)
        self.assertEqual(metrics["functions_needing_inspection"], 1)
        self.assertEqual(metrics["tokens"], 15)
        self.assertAlmostEqual(metrics["cost_usd"], 0.01)
        self.assertAlmostEqual(metrics["elapsed_seconds"], 3.0)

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


class EvaluateSignatureTests(unittest.TestCase):
    def test_sample_count_is_not_shadowed_by_the_run_list(self):
        from unittest.mock import patch
        import tempfile
        from pathlib import Path
        from twinrun import evaluation
        calls = []
        class FakePipeline:
            def __init__(self, *args, **kwargs):
                calls.append(kwargs.get("label"))
                raise ValueError("stop before any work")
        with tempfile.TemporaryDirectory() as td, \
             patch.object(evaluation, "shared_corpus", return_value=({"input.dat": "1\n"}, {})), \
             patch.object(evaluation, "Pipeline", FakePipeline):
            try:
                evaluation.evaluate(Path(td), modules=("m1_interest",), samples=2)
            except ValueError:
                pass
        self.assertTrue(calls)
