"""Deployment regression checks; no VM changes or paid model requests."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DeployTests(unittest.TestCase):
    def test_script_has_valid_bash_syntax(self):
        script = ROOT / "scripts/deploy.sh"
        self.assertTrue(script.exists(), "one-command deploy script missing")
        subprocess.run(["bash", "-n", str(script)], check=True)

    def test_help_needs_no_docker_or_secrets(self):
        script = ROOT / "scripts/deploy.sh"
        self.assertTrue(script.exists(), "one-command deploy script missing")
        result = subprocess.run(["bash", str(script), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--check", result.stdout)
        self.assertIn("--stop", result.stdout)

    def test_check_preserves_env_and_does_not_build_or_print_secrets(self):
        script = ROOT / "scripts/deploy.sh"
        self.assertTrue(script.exists(), "one-command deploy script missing")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "scripts").mkdir()
            (root / "deploy").mkdir()
            shutil.copy(script, root / "scripts/deploy.sh")
            (root / "compose.demo.yaml").write_text("services: {}\n")
            (root / ".env").write_text("GEMINI_API_KEY=secret-test-value\n")
            (root / "deploy/.env").write_text(
                "DEMO_PASSWORD_HASH=existing-hash\nHTTP_PORT=8087\nDEMO_REVIEW_TOKEN=test-token\n")
            binary = root / "bin"
            binary.mkdir()
            log = root / "commands"
            docker = binary / "docker"
            docker.write_text('#!/bin/bash\nprintf "%s\\n" "$*" >> "$COMMAND_LOG"\nexit 0\n')
            docker.chmod(0o755)
            result = subprocess.run(
                ["bash", str(root / "scripts/deploy.sh"), "--check"],
                env={**os.environ, "PATH": f"{binary}:{os.environ['PATH']}", "COMMAND_LOG": str(log)},
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / ".env").read_text(), "GEMINI_API_KEY=secret-test-value\n")
            self.assertIn("existing-hash", (root / "deploy/.env").read_text())
            self.assertNotIn("secret-test-value", result.stdout + result.stderr)
            self.assertNotIn("build", log.read_text())
            self.assertNotIn(" up ", log.read_text())

    @unittest.skipUnless(shutil.which("docker"), "Docker Compose not installed")
    def test_compose_only_exposes_proxy_and_shares_identical_scratch_path(self):
        compose = ROOT / "compose.demo.yaml"
        self.assertTrue(compose.exists(), "Compose deployment missing")
        result = subprocess.run(
            ["docker", "compose", "--env-file", "/dev/null", "-f", str(compose),
             "config", "--format", "json"],
            env={**os.environ, "DEMO_PASSWORD_HASH": "test-hash", "DEMO_REVIEW_TOKEN": "test-token"},
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        self.assertFalse(services["backend"].get("ports"))
        self.assertFalse(services["frontend"].get("ports"))
        self.assertEqual(services["proxy"]["ports"][0]["target"], 80)
        scratch = services["backend"]["environment"]["TMPDIR"]
        mounts = services["backend"]["volumes"]
        self.assertTrue(any(v["source"] == scratch == v["target"] for v in mounts))
        self.assertIn("basic_auth", (ROOT / "deploy/Caddyfile").read_text())
        self.assertNotIn("COPY . .", (ROOT / "deploy/backend.Dockerfile").read_text())

    @unittest.skipUnless(shutil.which("docker"), "Docker Compose not installed")
    def test_bcrypt_dollars_survive_compose_env_and_review_token_matches(self):
        self.assertTrue((ROOT / "compose.demo.yaml").exists(), "Compose deployment missing")
        bcrypt = "$2a$14$not-a-real-password-hash"
        with tempfile.NamedTemporaryFile(mode="w") as env:
            env.write(f"DEMO_PASSWORD_HASH='{bcrypt}'\nDEMO_REVIEW_TOKEN=sample-token\n")
            env.flush()
            result = subprocess.run(
                ["docker", "compose", "--env-file", env.name, "-f",
                 str(ROOT / "compose.demo.yaml"), "config", "--format", "json"],
                env={k: v for k, v in os.environ.items()
                     if k not in {"DEMO_PASSWORD_HASH", "DEMO_REVIEW_TOKEN"}},
                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        services = json.loads(result.stdout)["services"]
        # Compose may escape dollars in config output so it can be loaded again.
        rendered = services["proxy"]["environment"]["DEMO_PASSWORD_HASH"].replace("$$", "$")
        self.assertEqual(rendered, bcrypt)
        self.assertEqual(services["backend"]["environment"]["TWINRUN_REVIEW_TOKEN"],
                         services["proxy"]["environment"]["DEMO_REVIEW_TOKEN"])
