"""Regression for the review finding: the seed corpus hid real B0 divergences.

The fixtures are Gemini outputs recorded by the five-seed evaluation (B0 one-shot
and TwinRun on cobol_rt) for samples/m1_interest.
"""
import os
import tempfile
import unittest
from pathlib import Path

from twinrun.cli import files_in
from twinrun.engine import Pipeline

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "samples/m1_interest"
FIXTURES = Path(__file__).parent / "fixtures"


@unittest.skipUnless(os.getenv("TWINRUN_INTEGRATION") == "1", "Docker integration opt-in")
class M1RegressionTests(unittest.TestCase):
    def run_fixture(self, name, folder, generate):
        pipeline = Pipeline("program.cbl", (SAMPLE / "program.cbl").read_text(), files_in(SAMPLE / "copybooks"),
                            files_in(SAMPLE / "inputs"), folder, public_source=True)
        return pipeline.run(translation=(FIXTURES / name).read_text(), mutation=False, repair=False,
                            generate_inputs=generate)

    def test_seed_corpus_hides_b0_defects_that_generated_corpus_exposes(self):
        with tempfile.TemporaryDirectory() as td:
            seeds_only = self.run_fixture("m1_b0_gemini.py", Path(td) / "seeds", generate=False)
            generated = self.run_fixture("m1_b0_gemini.py", Path(td) / "generated", generate=True)
        self.assertTrue(seeds_only["parity"])
        self.assertFalse(generated["parity"])
        self.assertFalse(generated["splits"]["holdout"]["parity"])
        self.assertIn("OUT-INTEREST", generated["attribution"]["fields"])   # negative zero
        self.assertIn("OUT-NEXT-DATE", generated["attribution"]["fields"])  # PIC 9(8) overflow
        self.assertIn("CALCULATE-STATEMENT", generated["attribution"]["direct"])
        labels = {f["name"]: f["trust"] for f in generated["functions"]}
        self.assertEqual(labels["CALCULATE-STATEMENT"], "FAILING")

    def test_runtime_translation_keeps_parity_on_generated_corpus(self):
        with tempfile.TemporaryDirectory() as td:
            result = self.run_fixture("m1_twinrun_gemini.py", Path(td), generate=True)
        self.assertTrue(result["parity"], result["splits"])
        coverage = result["cobol_coverage"]
        self.assertEqual(coverage["paragraphs"]["CALCULATE-STATEMENT"]["ratio"], 1)
        # File-error paths cannot be reached by input data; coverage must say so.
        self.assertLess(coverage["paragraphs"]["OPEN-FILES"]["ratio"], 1)
