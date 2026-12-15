"""ID generation, UTC time helpers, and cross-platform filename checks."""

from __future__ import annotations

import re
import secrets
import time
from datetime import UTC, datetime

_PREFIX_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
_WIN_FORBIDDEN_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_WIN_RESERVED = {
    "CON",
    "PRN",
    "AUX",
    "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def utc_now() -> datetime:
    """Return a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def utc_now_iso() -> str:
    """Return an ISO-8601 UTC timestamp string ending in Z."""
    return utc_now().isoformat().replace("+00:00", "Z")


def generate_id(prefix: str) -> str:
    """Generate a sortable, unique, filesystem-safe ID: <prefix>-<12hex_ms><8hex_rand>."""
    if not _PREFIX_RE.fullmatch(prefix):
        raise ValueError(f"Invalid ID prefix {prefix!r}; expected lowercase alphanumeric/hyphens.")
    ms = int(time.time() * 1000)
    rand = secrets.token_hex(4)
    return f"{prefix}-{ms:012x}{rand}"


def is_windows_safe_name(name: str) -> bool:
    """Return True if *name* is a safe single filename component on Windows and POSIX."""
    if not name or name in {".", ".."} or name.endswith((".", " ")):
        return False
    if _WIN_FORBIDDEN_RE.search(name):
        return False
    stem = name.split(".", 1)[0].upper()
    return stem not in _WIN_RESERVED
