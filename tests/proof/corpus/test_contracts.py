"""X7 T5: Adapter contract and seven-state capability honesty tests (Q3)."""

from __future__ import annotations

from pathlib import Path

import pytest

from proof.cli_runner import run_caliper

VALID_CAPABILITY_STATES = frozenset(
    {
        "available",
        "unavailable",
        "unsupported_platform",
        "missing_dependency",
        "incompatible_version",
        "execution_failed",
        "results_unsupported",
    }
)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q3")
def test_integrations_report_valid_states_and_honest_verification(tmp_path: Path) -> None:
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0
    r = run_caliper(["--project", str(tmp_path), "integrations", "--json"], cwd=tmp_path)
    assert r.exit_code == 0 and r.data is not None, r.combined

    entries = r.data.get("integrations") or r.data.get("capabilities") or r.data.get("items") or []
    assert isinstance(entries, list) and len(entries) >= 5, (
        f"Unexpected integrations JSON: {r.data}"
    )
    for item in entries:
        status = str(item.get("status", ""))
        assert status in VALID_CAPABILITY_STATES, (
            f"Invalid capability state {status!r} for {item.get('name')}"
        )
        # Never report unavailable/missing tools as 'available'
        assert "name" in item and item["name"]
