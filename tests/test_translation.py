import unittest

from twinrun.translation import validate_translation


class TranslationValidationTests(unittest.TestCase):
    def test_accepts_schema_checked_function(self):
        result = validate_translation({
            "python": "def calculate(state):\n    return state\n",
            "source_lines": [4, 7],
            "assumptions": [],
        })
        self.assertEqual(result["source_lines"], [4, 7])

    def test_rejects_round_and_float(self):
        for expression in ("round(x, 2)", "float(x)", "1.2"):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                validate_translation({
                    "python": f"def calculate(x):\n    return {expression}\n",
                    "source_lines": [1, 2],
                    "assumptions": [],
                })

    def test_rejects_invalid_source_range(self):
        with self.assertRaises(ValueError):
            validate_translation({"python": "pass", "source_lines": [9, 1], "assumptions": []})

    def test_rejects_numeric_bypasses(self):
        for code in ("f = float\nx = f('1')", "import builtins as b\nx = b.round(1)",
                     "from builtins import float as f\nx = f(1)", "x = 1 / 2",
                     "x = 10 ** -2", "x = 1j", "f = getattr(__builtins__, 'float')",
                     "f = pow\nx = f(10, -2)", "import builtins as b\nf = getattr(b, 'float')"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                validate_translation({"python": code, "source_lines": [1, 2], "assumptions": []})
