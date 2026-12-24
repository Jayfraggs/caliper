"""Test-facing helpers for recording evidence, tool versions, and D-53 outcome classifications."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from proof.redact import redact_text


@dataclass
class _CurrentTestState:
    evidence: list[dict[str, Any]] = field(default_factory=list)
    tool_versions: dict[str, str] = field(default_factory=dict)
    status_override: str | None = None
    status_reason: str | None = None


_STATE = _CurrentTestState()


def reset_test_state() -> None:
    _STATE.evidence.clear()
    _STATE.tool_versions.clear()
    _STATE.status_override = None
    _STATE.status_reason = None


def snapshot_test_state() -> dict[str, Any]:
    return {
        "evidence": list(_STATE.evidence),
        "tool_versions": dict(_STATE.tool_versions),
        "status_override": _STATE.status_override,
        "status_reason": _STATE.status_reason,
    }


def evidence(
    command: str | list[str], exit_code: int | None, output_excerpt: str
) -> dict[str, Any]:
    """Attach a size-capped, redacted command evidence excerpt to the current proof test."""
    cmd_str = " ".join(command) if isinstance(command, list) else str(command)
    entry: dict[str, Any] = {
        "command": redact_text(cmd_str, max_chars=500),
        "exit_code": exit_code,
        "output_excerpt": redact_text(output_excerpt),
    }
    _STATE.evidence.append(entry)
    return entry


def record_tool_versions(versions: dict[str, str]) -> None:
    """Record exact tool versions observed by the current test (used by canary)."""
    for name, ver in versions.items():
        _STATE.tool_versions[str(name)] = str(ver)


def mark_not_applicable(reason: str, *, abort: bool = False) -> None:
    """Classify the current test as `not-applicable` with an explicit scope reason (D-53)."""
    if not reason.strip():
        raise ValueError("not-applicable reason must be non-empty.")
    _STATE.status_override = "not-applicable"
    _STATE.status_reason = reason.strip()
    if abort:
        import pytest

        pytest.skip(reason.strip())


def assert_expected_unsupported(
    *,
    capability: str,
    observed_status: str,
    expected_statuses: tuple[str, ...] = ("unsupported", "unavailable", "not_installed"),
    reason: str,
) -> None:
    """Actively assert an unsupported capability status and classify the record (D-53)."""
    if not reason.strip():
        raise ValueError("expected-unsupported reason must be non-empty.")
    if observed_status not in expected_statuses:
        raise AssertionError(
            f"Capability {capability!r} reported {observed_status!r}, "
            f"expected one of {expected_statuses!r} (reason: {reason})."
        )
    _STATE.status_override = "expected-unsupported"
    _STATE.status_reason = f"{capability}: {observed_status} — {reason.strip()}"


def mark_not_implemented(reason: str, *, docs_path: Path, expected_text: str) -> None:
    """Classify a test as `not-implemented` only after verifying the docs say so (D-53, D-63)."""
    if not reason.strip():
        raise ValueError("not-implemented reason must be non-empty.")
    text = docs_path.read_text(encoding="utf-8")
    if expected_text not in text:
        raise AssertionError(
            f"Docs at {docs_path} do not document {expected_text!r} as not implemented."
        )
    _STATE.status_override = "not-implemented"
    _STATE.status_reason = reason.strip()
