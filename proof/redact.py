"""Single redaction helper for proof suite evidence and datasets (D-60)."""

from __future__ import annotations

import os
import re
from collections.abc import Sequence

DEFAULT_MAX_CHARS = 4000

_TOKEN_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b"), "<REDACTED_GITHUB_TOKEN>"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"), "<REDACTED_GITHUB_TOKEN>"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b"), "<REDACTED_API_KEY>"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "<REDACTED_AWS_KEY>"),
    (re.compile(r"(?i)(Bearer\s+)[A-Za-z0-9._~+/=-]{12,}"), r"\1<REDACTED_TOKEN>"),
    (
        re.compile(
            r"(?i)\b([A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|PASSWD|API_KEY|PRIVATE_KEY|CREDENTIAL)[A-Z0-9_]*)"
            r"(\s*[:=]\s*)([^\s'\",;]+|'[^']*'|\"[^\"]*\")"
        ),
        r"\1\2<REDACTED_VALUE>",
    ),
)

_PATH_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"/home/[A-Za-z0-9._-]+"), "<HOME>"),
    (re.compile(r"/Users/[A-Za-z0-9._-]+"), "<HOME>"),
    (re.compile(r"[A-Za-z]:\\Users\\[A-Za-z0-9._ -]+"), "<HOME>"),
    (re.compile(r"[A-Za-z]:/Users/[A-Za-z0-9._ -]+"), "<HOME>"),
    (re.compile(r"/home/runner/work/[^\s'\",;]+"), "<WORKSPACE>"),
    (re.compile(r"D:\\a\\[^\s'\",;]+"), "<WORKSPACE>"),
)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

_SENSITIVE_ENV_SUBSTRINGS = (
    "TOKEN",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "API_KEY",
    "PRIVATE_KEY",
    "CREDENTIAL",
    "AUTH",
)


def _dynamic_secrets(
    *,
    extra_paths: Sequence[str] = (),
    extra_secrets: Sequence[str] = (),
) -> tuple[list[str], list[str], list[str]]:
    paths: list[str] = []
    for key in ("HOME", "USERPROFILE", "GITHUB_WORKSPACE", "RUNNER_WORKSPACE", "RUNNER_TEMP"):
        val = os.environ.get(key)
        if val and len(val) >= 4:
            paths.append(val)
    for p in extra_paths:
        if p and len(p) >= 4:
            paths.append(p)
    # Longest first so workspace paths match before HOME prefixes
    paths = sorted(set(paths), key=len, reverse=True)

    secrets: list[str] = []
    for key, val in os.environ.items():
        if not val or len(val) < 8:
            continue
        upper = key.upper()
        if any(tok in upper for tok in _SENSITIVE_ENV_SUBSTRINGS):
            secrets.append(val)
    for s in extra_secrets:
        if s and len(s) >= 4:
            secrets.append(s)
    secrets = sorted(set(secrets), key=len, reverse=True)

    users: list[str] = []
    for key in ("USER", "USERNAME", "LOGNAME"):
        val = os.environ.get(key)
        if val and len(val) >= 3 and val.lower() not in {"root", "user", "runner"}:
            users.append(val)
    users = sorted(set(users), key=len, reverse=True)
    return paths, secrets, users


def redact_text(
    text: str,
    *,
    max_chars: int = DEFAULT_MAX_CHARS,
    extra_paths: Sequence[str] = (),
    extra_secrets: Sequence[str] = (),
) -> str:
    """Redact user names, home/workspace paths, tokens, secrets, and emails, then cap length."""
    if not text:
        return ""
    out = text
    paths, secrets, users = _dynamic_secrets(extra_paths=extra_paths, extra_secrets=extra_secrets)

    for secret in secrets:
        out = out.replace(secret, "<REDACTED_SECRET>")

    for p in paths:
        label = "<WORKSPACE>" if "work" in p.lower() else "<HOME>"
        out = out.replace(p, label)
        out = out.replace(p.replace("\\", "/"), label)

    for pattern, repl in _TOKEN_PATTERNS:
        out = pattern.sub(repl, out)

    for pattern, repl in _PATH_PATTERNS:
        out = pattern.sub(repl, out)

    out = _EMAIL_RE.sub("<REDACTED_EMAIL>", out)

    for username in users:
        out = re.sub(rf"\b{re.escape(username)}\b", "<USER>", out)

    if max_chars > 0 and len(out) > max_chars:
        head = max_chars // 2
        tail = max_chars - head
        marker = f"\n[...truncated {len(out) - max_chars} chars...]\n"
        out = out[:head] + marker + out[-tail:]
    return out


def find_redaction_leaks(text: str) -> list[str]:
    """Scan serialized dataset/site text for unredacted secrets, emails, or runner paths."""
    findings: list[str] = []
    checks: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{16,}\b")),
        ("github_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
        ("aws_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
        ("home_path_posix", re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+")),
        ("home_path_win", re.compile(r"[A-Za-z]:[\\/]Users[\\/][A-Za-z0-9._ -]+")),
        ("email", _EMAIL_RE),
    )
    for name, pattern in checks:
        if pattern.search(text):
            findings.append(name)
    return findings
