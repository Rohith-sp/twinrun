import unittest
from twinrun.mutation import mutants


class MutationTests(unittest.TestCase):
    def test_zero_cap_does_not_run_any_mutants(self):
        self.assertEqual(mutants("def f():\n    return 1\n", cap=0), [])
    def test_mutations_are_parseable_and_seeded_and_source_linked(self):
        import ast
        source = "def fee(x):\n    if x < 10:\n        return -x\n    return 0\n"
        first = mutants(source, cap=5, seed=42)
        self.assertEqual(first, mutants(source, cap=5, seed=42))
        self.assertTrue(first)
        self.assertLessEqual(len(first), 5)
        for item in first:
            ast.parse(item["python"])
            self.assertNotEqual(item["python"], source)
            self.assertEqual(item["function"], "fee")
            self.assertGreater(item["line"], 0)
