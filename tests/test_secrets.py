import unittest
from twinrun.secrets import find_secrets


class SecretTests(unittest.TestCase):
    def test_detects_google_keys_without_returning_secret(self):
        key = "AIza" + "a" * 35
        findings = find_secrets("GEMINI_API_KEY=" + key)
        self.assertTrue(findings)
        self.assertNotIn(key, str(findings))

    def test_env_template_is_not_flagged(self):
        self.assertEqual(find_secrets("GEMINI_API_KEY=\nGEMINI_MODEL=\n"), [])
