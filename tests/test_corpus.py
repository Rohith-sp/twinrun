import unittest
from decimal import Decimal

from twinrun.corpus import generate_records, harvest_literals, numeric_values, split_holdout
from twinrun.inputs import validate_records
from twinrun.runtime import parse_pic

LAYOUT = [{"name": "ID", "pic": "9(3)", "offset": 0, "length": 3},
          {"name": "SIGN", "pic": "X", "offset": 3, "length": 1},
          {"name": "AMT", "pic": "9(3)V99", "offset": 4, "length": 5}]
ANALYSIS = {"ast": [{"source": 'IF SIGN = "-"'}, {"source": "IF AMT > 500"}]}


class CorpusTests(unittest.TestCase):
    def test_numeric_boundaries_include_zero_unit_max_and_literal_neighbours(self):
        values = numeric_values(parse_pic("9(3)V99"), {Decimal("500")})
        for expected in ("0", "0.01", "999.99", "999.98", "499.99", "500", "500.01"):
            self.assertIn(Decimal(expected), values)
        self.assertTrue(all(v >= 0 for v in values))
        signed = numeric_values(parse_pic("S9(2)"), set())
        self.assertIn(Decimal("-99"), signed)

    def test_literals_are_harvested_from_procedure_statements(self):
        numbers, texts = harvest_literals(ANALYSIS)
        self.assertIn(Decimal("500"), numbers)
        self.assertIn("-", texts)

    def test_generated_records_are_valid_deterministic_and_exclude_seeds(self):
        seeds = ["001+00100"]
        first = generate_records(LAYOUT, seeds, ANALYSIS, seed=7)
        self.assertEqual(first, generate_records(LAYOUT, seeds, ANALYSIS, seed=7))
        self.assertNotIn(seeds[0], first)
        self.assertEqual(validate_records("".join(r + "\n" for r in first), LAYOUT), first)
        # The harvested comparison literal reaches the text field.
        self.assertTrue(any(r[3] == "-" for r in first))

    def test_holdout_split_is_disjoint_and_complete(self):
        records = [str(i) for i in range(10)]
        train, holdout = split_holdout(records)
        self.assertEqual(sorted(train + holdout), sorted(records))
        self.assertFalse(set(train) & set(holdout))
        self.assertEqual(holdout, ["3", "7"])
