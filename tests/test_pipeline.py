import tempfile
import unittest
from pathlib import Path

from twinrun.pipeline import freeze_corpus, dependency_order, safe_name, load_corpus


class PipelineTests(unittest.TestCase):
    def test_corpus_hash_is_order_independent_and_inputs_are_frozen(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            a = freeze_corpus({"a.dat": "123\n", "b.dat": "456\n"}, root / "a")
            b = freeze_corpus({"b.dat": "456\n", "a.dat": "123\n"}, root / "b")
            self.assertEqual(a, b)
            self.assertEqual((root / "a" / "a.dat").read_text(), "123\n")

    def test_path_traversal_and_reserved_program_name_are_rejected(self):
        for name in ("../key", "/etc/passwd", "program.py", ".env", "a/b", "corpus.sha256", "corpus.manifest.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                safe_name(name)

    def test_replacing_snapshot_removes_old_records_and_detects_tampering(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "corpus"
            freeze_corpus({"a.dat": "001", "b.dat": "002"}, root)
            freeze_corpus({"a.dat": "003"}, root)
            self.assertEqual(load_corpus(root), {"a.dat": "003"})
            self.assertFalse((root / "b.dat").exists())
            (root / "a.dat").write_text("999")
            with self.assertRaises(ValueError):
                load_corpus(root)

    def test_translation_orders_callees_before_callers(self):
        analysis = {"paragraphs": [{"name": "MAIN"}, {"name": "CHILD"}],
                    "calls": [{"from": "MAIN", "to": "CHILD"}]}
        self.assertEqual(dependency_order(analysis), ["CHILD", "MAIN"])

    def test_recursive_dependency_is_reported_not_looped(self):
        with self.assertRaises(ValueError):
            dependency_order({"paragraphs": [{"name": "MAIN"}], "calls": [{"from": "MAIN", "to": "MAIN"}]})
