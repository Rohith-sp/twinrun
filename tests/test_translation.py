import unittest

from twinrun.translation import validate_module, validate_translation


class TranslationValidationTests(unittest.TestCase):
    def test_rejects_raw_arithmetic_on_cobol_fields(self):
        for operation in ("+", "-", "*", "//", "%"):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                validate_translation({"python": f"def fee(state):\n    return state['AMOUNT'] {operation} 2\n",
                                      "source_lines": [1, 2], "assumptions": []})
    def test_rejects_invalid_cobol_rt_import_names(self):
        for code in ("from cobol_rt import cobol_rt", "from cobol_rt import *",
                     "from cobol_rt import float, display"):
            with self.subTest(code=code), self.assertRaises(ValueError):
                validate_translation({"python": code, "source_lines": [1, 2], "assumptions": []})

    def test_accepts_documented_cobol_rt_imports(self):
        validate_translation({"python": "from cobol_rt import display, move\nimport cobol_rt",
                              "source_lines": [1, 2], "assumptions": []})

    def test_module_validation_rejects_unknown_cobol_rt_member(self):
        with self.assertRaises(ValueError):
            validate_module("import cobol_rt\ndef main():\n    return cobol_rt.invented(1)\n")

    def test_module_validation_rejects_undefined_call_target(self):
        with self.assertRaises(ValueError):
            validate_module("def main():\n    state = initial_state()\n    main_logic(state)\n")
        with self.assertRaises(ValueError):
            validate_module("def main():\n    state = initial_state()\n    missing(state)\n")

    def test_module_validation_accepts_defined_helpers_builtins_and_locals(self):
        validate_module(
            "import cobol_rt\n"
            "def initial_state():\n    return {}\n"
            "def helper(state):\n    def nested():\n        return 1\n    return nested()\n"
            "def main():\n    state = initial_state()\n    helper(state)\n    print(len(state))\n"
        )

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


class IntegerArithmeticTests(unittest.TestCase):
    def check(self, code):
        return validate_translation({"python": code, "source_lines": [1, 2], "assumptions": []})

    def test_counter_and_index_arithmetic_is_allowed(self):
        self.check("def loop(state):\n    i = 0\n    while i < 3:\n        i += 1\n    return i * 2\n")
        self.check("def table(state):\n    for i in range(len(state['ROWS'])):\n        j = i + 1\n        state['ROWS'][j - 1] = j\n")

    def test_field_values_and_their_aliases_stay_forbidden(self):
        for code in (
            "def f(state):\n    x = state['AMT']\n    return x + 1\n",
            "def f(state):\n    n = 0\n    n = state['AMT']\n    return n + 1\n",
            "def f(state):\n    total = 0\n    total += state['AMT']\n",
            "def f(state, n):\n    return n + 1\n",
            "import cobol_rt\ndef f(state):\n    x = cobol_rt.add(1, 2)\n    return x * 2\n",
            "def f(state):\n    for x in state['ROWS']:\n        y = x + 1\n",
            "def f(state):\n    i = 0\n    return i / 2\n",
            "def f(state):\n    i = int(state['AMT'])\n    return i + 1\n",
        ):
            with self.subTest(code=code), self.assertRaises(ValueError):
                self.check(code)
