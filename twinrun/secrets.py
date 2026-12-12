"""Detect accidentally committed credentials without ever echoing them.

Only a small set of well-known token shapes is recognised, and findings
report the location plus a redacted label, never the secret itself.
"""

from __future__ import annotations

import re

# Order matters only for readability; each pattern is independent.
_PATTERNS = (
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z_\-]{35}")),
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("groq_api_key", re.compile(r"gsk_[0-9A-Za-z]{40,}")),
    ("anthropic_api_key", re.compile(r"sk-ant-[0-9A-Za-z_\-]{20,}")),
    ("openrouter_api_key", re.compile(r"sk-or-v1-[0-9a-f]{40,}")),
    ("github_token", re.compile(r"gh[pousr]_[0-9A-Za-z]{36,}")),
    ("private_key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)


def find_secrets(text: str) -> list[dict[str, str]]:
    """Return redacted findings for any credential-looking text.

    The returned mappings carry ``kind`` and ``line`` only. Callers must not
    receive the matched value, so it can never end up in logs or reports.
    """
    findings: list[dict[str, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in _PATTERNS:
            if pattern.search(line):
                findings.append({"kind": kind, "line": str(number)})
                break
    return findings


def redact(text: str) -> str:
    """Replace recognised credentials with a fixed marker."""
    for _, pattern in _PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text
