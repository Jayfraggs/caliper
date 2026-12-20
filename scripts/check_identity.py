#!/usr/bin/env python3
"""Check that legacy 'performance-engineer' identifiers do not leak outside allowlisted files.

Standard library only. Exits non-zero if a forbidden identifier is found.
Warns on title-case 'Performance Engineer' outside the allowlist for human review.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_RE = re.compile(r"/?performance-engineer", re.IGNORECASE)
WARN_RE = re.compile(r"Performance Engineer")

ALLOWLIST_EXACT = {
    "CHANGELOG.md",
    "docs/audits/v1-audit.md",
    "docs/decisions.md",
    "docs/migration-plan.md",
    "scripts/check_identity.py",
}
ALLOWLIST_PREFIXES = (
    "docs/history/",
    "docs/caliper-prompt-pack/",
    "_site/",
    ".git/",
)


def is_allowlisted(rel: str) -> bool:
    if rel in ALLOWLIST_EXACT:
        return True
    return any(rel.startswith(prefix) for prefix in ALLOWLIST_PREFIXES)


def main() -> int:
    failures: list[str] = []
    warnings: list[str] = []

    for path in sorted(ROOT.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if is_allowlisted(rel):
            continue
        if path.suffix in {".jpeg", ".jpg", ".png", ".zip", ".pyc"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        for lineno, line in enumerate(text.splitlines(), start=1):
            if FORBIDDEN_RE.search(line):
                failures.append(f"{rel}:{lineno}: {line.strip()}")
            elif WARN_RE.search(line):
                warnings.append(f"{rel}:{lineno}: {line.strip()}")

    for w in warnings:
        print(f"WARN  {w}")
    for f in failures:
        print(f"FAIL  {f}")

    if failures:
        print(f"\nIdentity check failed: {len(failures)} forbidden hit(s), {len(warnings)} warning(s).")
        return 1

    print(f"Identity check passed (0 forbidden hits, {len(warnings)} warning(s)).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
