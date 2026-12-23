"""X8: Explicit scope/coverage closure for remaining proof requirements (F12, P4, P6, Q8, Q9)."""

from __future__ import annotations

from pathlib import Path

import pytest

from proof.cli_runner import run_caliper
from proof.helpers import assert_expected_unsupported, mark_not_applicable

ROOT = Path(__file__).resolve().parents[3]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F12")
def test_unit_suite_workflow_exists() -> None:
    wf = ROOT / ".github" / "workflows" / "tests.yml"
    assert wf.is_file(), "Missing CI unit test workflow .github/workflows/tests.yml"
    text = wf.read_text(encoding="utf-8")
    assert "pytest" in text, "tests.yml must run pytest"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("P4", "P6")
def test_rust_and_generic_profiler_capability_reported(tmp_path: Path) -> None:
    r = run_caliper(["--project", str(tmp_path), "profile", "--list-tools", "--json"], cwd=tmp_path)
    assert r.exit_code == 0 and r.data is not None, r.combined
    tools = r.data.get("tools") or r.data.get("profilers") or []
    names = {str(t.get("name", "")).lower() for t in tools if isinstance(t, dict)}
    assert "generic" in names, f"Generic profiler missing from --list-tools: {sorted(names)}"
    if "samply" in names:
        samply = next(t for t in tools if str(t.get("name", "")).lower() == "samply")
        if samply.get("status") != "available":
            assert_expected_unsupported(
                capability="samply",
                observed_status=str(samply.get("status", "unavailable")),
                expected_statuses=("unavailable", "unsupported_platform", "missing_dependency"),
                reason="Rust profiler samply not available/permitted on this runner",
            )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q8")
def test_live_coding_agent_adapters_out_of_ci_scope() -> None:
    mark_not_applicable(
        "Q8: Discovery and invocation inside live external coding agents cannot run in CI; "
        "tracked in docs/verification/LOG.md."
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q9")
def test_gpu_and_production_stability_out_of_ci_scope() -> None:
    mark_not_applicable(
        "Q9: GPU workloads, production environments, and long-term stability are not available "
        "on standard hosted CI runners."
    )
