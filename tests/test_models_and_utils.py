"""Tests for L0 models, IDs, exit codes, and capability registry."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from caliper.integrations import CapabilityRegistry
from caliper.models import CapabilityResult, CapabilityStatus, ExitCode, RecordEnvelope
from caliper.utils import generate_id, is_windows_safe_name, utc_now


def test_generate_id_is_sortable_and_windows_safe() -> None:
    id1 = generate_id("proj")
    id2 = generate_id("proj")
    assert id1.startswith("proj-")
    assert id1 != id2
    assert is_windows_safe_name(id1)
    assert is_windows_safe_name(id2)


@pytest.mark.parametrize("bad", ["CON", "nul.txt", "a:b", "bad/name", "trailing.", "trailing "])
def test_windows_unsafe_names_rejected(bad: str) -> None:
    assert not is_windows_safe_name(bad)


def test_record_envelope_requires_utc_and_safe_ids() -> None:
    env = RecordEnvelope(
        id=generate_id("rec"), project_id=generate_id("proj"), created_at=utc_now()
    )
    assert env.created_at.tzinfo == UTC

    with pytest.raises(ValidationError):
        RecordEnvelope(
            id="rec-1",
            project_id="proj-1",
            created_at=datetime(2026, 1, 1, 12, 0, 0),  # naive datetime
        )

    with pytest.raises(ValidationError):
        RecordEnvelope(id="CON", project_id="proj-1")


def test_exit_codes_0_to_9_unique() -> None:
    values = [int(code) for code in ExitCode]
    assert sorted(values) == list(range(10))


def test_capability_registry_handles_probe_exception() -> None:
    reg = CapabilityRegistry()
    reg.register(
        "ok-tool",
        lambda: CapabilityResult(
            name="ok-tool",
            category="test",
            status=CapabilityStatus.AVAILABLE,
            reason="present",
        ),
    )

    def _boom() -> CapabilityResult:
        raise RuntimeError("boom")

    reg.register("broken-tool", _boom)
    results = {r.name: r for r in reg.check_all()}
    assert results["ok-tool"].status == CapabilityStatus.AVAILABLE
    assert results["broken-tool"].status == CapabilityStatus.EXECUTION_FAILED
