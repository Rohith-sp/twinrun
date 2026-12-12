import json
import tempfile
import unittest
import os
from pathlib import Path
from unittest.mock import patch

from twinrun.engine import Pipeline, coverage_for_function, function_name, validate_file_widths

SOURCE = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. FEE.
       PROCEDURE DIVISION.
       MAIN-PARA.
           DISPLAY 'hello'.
           STOP RUN.
"""


class EngineTests(unittest.TestCase):
    def test_entrypoint_names_do_not_collide_with_translated_paragraphs(self):
        self.assertEqual(function_name("MAIN"), "main_para")
        self.assertEqual(function_name("INITIAL-STATE"), "initial_state_para")
        self.assertEqual(function_name("CALCULATE-STATEMENT"), "calculate_statement")

    def test_sequential_file_width_must_match_copybook_record(self):
        analysis = {"files": [{"assign": '"output.dat"', "record_length": 44}]}
        with self.assertRaises(ValueError):
            validate_file_widths("import cobol_rt\ncobol_rt.SequentialFile('output.dat', 83)\n", analysis)
        validate_file_widths("import cobol_rt\ncobol_rt.SequentialFile('output.dat', 44)\n", analysis)
    def test_baseline_ignores_twinrun_subset_gate(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("x.cbl", SOURCE, {}, {}, Path(td), public_source=True, baseline=True)
            pipeline.analysis = {"unsupported": [{"line": 1, "construct": "BINARY"}],
                                 "expanded_source": SOURCE, "paragraphs": []}
            with patch.object(pipeline, "ask", return_value={"python": "print('hi')\n",
                                                             "source_lines": [1, 1], "assumptions": []}), \
                 patch.object(pipeline, "save_translation"):
                pipeline.translate()
            self.assertIn("print", pipeline.code)

    def test_twinrun_still_fails_closed_on_unsupported_constructs(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("x.cbl", SOURCE, {}, {}, Path(td), public_source=True)
            pipeline.analysis = {"unsupported": [{"line": 1, "construct": "BINARY"}],
                                 "expanded_source": SOURCE, "paragraphs": []}
            with self.assertRaises(ValueError) as caught:
                pipeline.translate()
            # web/components/dashboard/steps.ts (subsetBlocked) matches this prefix.
            self.assertTrue(str(caught.exception).startswith("Unsupported COBOL"))

    def make_passing_pipeline(self, folder):
        pipeline = Pipeline("fee.cbl", SOURCE, {}, {}, folder, public_source=True)
        pipeline.prepare()
        pipeline.code = "def main_para(state):\n    return 1\n"
        pipeline.comparison = {"parity": True, "matched": 1, "total": 1,
                               "outputs": {"stdout": {"matched": 1, "total": 1, "differences": []}}}
        pipeline.python = {"coverage": {"files": {"program.py": {"executed_lines": [1, 2]}}}}
        return pipeline

    def test_infrastructure_failure_does_not_kill_mutants(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make_passing_pipeline(Path(td))
            bad = {"status": "environment_error", "stdout": "", "stderr": "Docker unavailable",
                   "files": {}, "exit_code": 125}
            with patch.object(pipeline, "run_oracle", return_value=bad), \
                 patch.object(pipeline.sandbox, "run_many", side_effect=lambda stage, jobs: [bad] * len(jobs)):
                results = pipeline.mutate()
            self.assertTrue(results)
            self.assertEqual(results[0]["status"], "invalid")
            self.assertNotEqual(pipeline.result["functions"][0]["trust"], "TESTED")

    def test_global_unsupported_declaration_prevents_tested_label(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make_passing_pipeline(Path(td))
            pipeline.analysis["unsupported"] = [{"line": 1, "construct": "SIGN", "paragraph": None}]
            result = pipeline.summarize([{"function": "main_para", "status": "killed"}])
            self.assertEqual(result["functions"][0]["trust"], "UNTESTED")
    def test_requires_explicit_public_source_consent(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError):
            Pipeline("fee.cbl", SOURCE, {}, {}, Path(td), public_source=False)

    def test_prepare_freezes_inputs_and_records_source_provenance(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("fee.cbl", SOURCE, {}, {"input.dat": "001\n"}, Path(td), public_source=True)
            analysis = pipeline.prepare()
            self.assertTrue(analysis["paragraphs"])
            self.assertEqual((Path(td) / "corpus/input.dat").read_text(), "001\n")
            provenance = json.loads((Path(td) / "provenance.json").read_text())
            self.assertTrue(provenance["source_sha256"])
            self.assertEqual(provenance["translation_origin"], "not_generated")

    def test_missing_credentials_saves_failed_state_and_ledger(self):
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {"GEMINI_API_KEY": "", "GEMINI_MODEL": ""}):
            pipeline = Pipeline("fee.cbl", SOURCE, {}, {}, Path(td), public_source=True,
                                config={"model": "", "image": "none"})
            with self.assertRaises(ValueError):
                pipeline.run(mutation=False, repair=False)
            state = json.loads((Path(td) / "state.json").read_text())
            self.assertEqual(state["status"], "failed")
            self.assertTrue((Path(td) / "ledger.jsonl").exists())

    def test_function_definition_line_alone_is_not_execution(self):
        source = "def dormant():\n    return 1\n"
        reached, _ = coverage_for_function(source, "dormant", {"files": {"program.py": {"executed_lines": [1]}}})
        self.assertFalse(reached)

    def test_failed_execution_never_looks_like_completed_parity(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("fee.cbl", SOURCE, {}, {}, Path(td), public_source=True)
            with patch.object(pipeline.sandbox, "run", return_value={
                "status": "environment_error", "exit_code": 125, "stdout": "",
                "stderr": "missing runtime image", "files": {}}):
                with self.assertRaises(RuntimeError):
                    pipeline.run(translation="print('hello')", mutation=False, repair=False)
            self.assertEqual(json.loads((Path(td) / "state.json").read_text())["status"], "failed")

    @unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
    def test_real_cobol_and_python_run_produce_evidence_pack(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("fee.cbl", SOURCE, {}, {}, Path(td), public_source=True)
            result = pipeline.run(translation="def main_para(state):\n    print('hello')\nmain_para({})\n",
                                  mutation=False, repair=False)
            self.assertTrue(result["parity"], result)
            self.assertEqual(result["matched"], 1)
            self.assertEqual(result["functions"][0]["trust"], "PARTIAL")
            self.assertTrue((Path(td) / "report.html").exists())


class RepairTests(unittest.TestCase):
    def make(self, folder):
        pipeline = Pipeline("fee.cbl", SOURCE, {}, {"input.dat": "001\n"}, folder, public_source=True,
                            holdout={"input.dat": "777\n"})
        pipeline.prepare()
        pipeline.code = "def main_para(state):\n    return 1\n"
        failing = {"parity": False, "matched": 0, "total": 1, "oracle_status": "ok", "python_status": "ok",
                   "outputs": {"out.dat": {"matched": 0, "total": 1, "differences": [
                       {"record": 1, "expected": "TRAIN-EXPECTED", "actual": "x"}]}}}
        pipeline.comparison, pipeline.python = failing, {"stderr": "", "coverage": {}}
        pipeline.holdout_comparison = {**failing, "outputs": {"out.dat": {"matched": 0, "total": 1, "differences": [
            {"record": 1, "expected": "HOLDOUT-SECRET", "actual": "x"}]}}}
        return pipeline

    def test_repair_prompt_uses_expanded_source_and_never_holdout_records(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make(Path(td))
            prompts = []
            def ask(prompt, **kwargs):
                prompts.append(prompt)
                return {"python": "def other(state):\n    return 1\n", "source_lines": [1, 1], "assumptions": []}
            with patch.object(pipeline, "ask", side_effect=ask), patch.object(pipeline, "execute") as execute:
                pipeline.repair(max_attempts=2)
            self.assertTrue(prompts)
            self.assertIn("TRAIN-EXPECTED", prompts[0])
            self.assertNotIn("HOLDOUT-SECRET", "".join(prompts))
            self.assertIn("SOURCE (COPY expanded)", prompts[0])
            # The proposal dropped main_para: rejected by validation, never executed.
            execute.assert_not_called()
            self.assertIn("removed paragraph functions", prompts[1])

    def test_holdout_corpus_is_frozen_separately(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make(Path(td))
            self.assertEqual((Path(td) / "holdout/input.dat").read_text(), "777\n")
            self.assertEqual((Path(td) / "corpus/input.dat").read_text(), "001\n")
            provenance = json.loads((Path(td) / "provenance.json").read_text())
            self.assertTrue(provenance["holdout_sha256"])


class CoverageGuidedInputTests(unittest.TestCase):
    LAYOUT = [{"name": "N", "pic": "9(3)", "usage": "DISPLAY", "offset": 0, "length": 3}]

    def make(self, folder):
        pipeline = Pipeline("fee.cbl", SOURCE, {}, {"input.dat": "001\n"}, folder, public_source=True)
        pipeline.prepare()
        pipeline.analysis = {**pipeline.analysis, "input_layouts": {"input.dat": self.LAYOUT},
                             "source_map": [{"file": "<source>", "line": n} for n in range(1, 10)],
                             "paragraphs": [{"name": "P", "line": 1}],
                             "ast": [{"verb": "MOVE", "line": 2, "paragraph": "P", "reads": [], "writes": []},
                                     {"verb": "DISPLAY", "line": 3, "paragraph": "P", "reads": [], "writes": []}]}
        return pipeline

    def oracle_hits(self, pipeline):
        # Line 3 executes only when the corpus contains record 500.
        hits = {"module.cbl:2": 1}
        if "500" in (pipeline.root / "corpus/input.dat").read_text():
            hits["module.cbl:3"] = 1
        return {"status": "ok", "trace": {"hits": hits}}

    def test_kept_records_must_raise_oracle_coverage(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make(Path(td))
            prompts = []
            def ask(prompt, **kwargs):
                prompts.append(prompt)
                return {"records": ["500", "bad", "12", "012"]}
            with patch.object(pipeline, "ask", side_effect=ask), \
                 patch.object(pipeline, "run_oracle", side_effect=lambda split="train": self.oracle_hits(pipeline)):
                kept = pipeline.coverage_guided_inputs()
            self.assertEqual(kept, 2)  # "bad" and "12" fail layout validation
            self.assertIn("DISPLAY", prompts[0])
            self.assertIn("500", (Path(td) / "corpus/input.dat").read_text())

    def test_records_without_coverage_gain_are_discarded(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = self.make(Path(td))
            with patch.object(pipeline, "ask", return_value={"records": ["123"]}), \
                 patch.object(pipeline, "run_oracle", side_effect=lambda split="train": self.oracle_hits(pipeline)):
                kept = pipeline.coverage_guided_inputs()
            self.assertEqual(kept, 0)
            self.assertEqual((Path(td) / "corpus/input.dat").read_text(), "001\n")


class BaselineRepairTests(unittest.TestCase):
    def test_b1_repair_accepts_plain_python_without_cobol_rt(self):
        with tempfile.TemporaryDirectory() as td:
            pipeline = Pipeline("fee.cbl", SOURCE, {}, {}, Path(td), public_source=True, baseline=True, label="B1")
            pipeline.prepare()
            code = pipeline.validate_candidate({"python": "def main():\n    print(round(0.5 * 3))\n"}, "def main():\n    pass\n")
            self.assertIn("round", code)
            with self.assertRaises(ValueError):
                pipeline.validate_candidate({"python": "def other():\n    pass\n"}, "def main():\n    pass\n")
