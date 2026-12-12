import unittest
from twinrun.inputs import augment_inputs, validate_records


class InputTests(unittest.TestCase):
    def test_fixed_binary_records_preserve_control_bytes(self):
        self.assertEqual(validate_records("001002", [{"name": "N", "pic": "9(3)", "offset": 0, "length": 3}],
                                          line_sequential=False), ["001", "002"])
        layout = [{"name": "N", "pic": "9(3)", "usage": "COMP-3", "offset": 0, "length": 2}]
        self.assertEqual(validate_records("\x85\x0c", layout, line_sequential=False), ["\x85\x0c"])
    def test_rejects_malformed_seed_record_against_layout(self):
        layout = [{"name": "ACCOUNT", "pic": "9(3)", "offset": 0, "length": 3},
                  {"name": "NAME", "pic": "X(2)", "offset": 3, "length": 2}]
        with self.assertRaises(ValueError):
            validate_records("12AAB\n", layout)
        with self.assertRaises(ValueError):
            validate_records("001A\n", layout)
        self.assertEqual(validate_records("001AB\n", layout), ["001AB"])

    def test_drops_invalid_generated_records_and_retains_seed(self):
        analysis = {"hazards": [], "input_layouts": {"input.dat": [{"name": "N", "pic": "9(3)", "offset": 0, "length": 3}]}}
        def propose(*args, **kwargs):
            return {"records": ["999", "bad", "1"]}
        result = augment_inputs({"input.dat": "001\n"}, analysis, propose)
        self.assertIn("001", result["input.dat"])
        self.assertIn("999", result["input.dat"])
        self.assertNotIn("bad", result["input.dat"])

    def test_without_layout_does_not_claim_validation_or_add_guessed_records(self):
        result = augment_inputs({"input.dat": "001\n"}, {"hazards": []}, None)
        self.assertEqual(result, {"input.dat": "001\n"})
