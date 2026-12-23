"""X8: Unit tests for sabotage harness safety + live clean-copy sabotage proof (D-64)."""

from __future__ import annotations

from pathlib import Path

import pytest

from proof.sabotage import AnchorError, apply_mutation, load_catalog, run_defect


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("Q4")
def test_sabotage_anchor_errors_and_ambiguity(tmp_path: Path) -> None:
    target = tmp_path / "mod.py"
    target.write_text("x = 1\nx = 1\ny = 2\n", encoding="utf-8")

    # Missing file
    with pytest.raises(AnchorError, match="not found"):
        apply_mutation(
            tmp_path,
            {
                "id": "T-MISS",
                "mutation": {"file": "nope.py", "variants": [{"find": "a", "replace": "b"}]},
            },
        )
    # Ambiguous anchor (>1 match)
    with pytest.raises(AnchorError, match="ambiguous"):
        apply_mutation(
            tmp_path,
            {
                "id": "T-AMB",
                "mutation": {"file": "mod.py", "variants": [{"find": "x = 1", "replace": "x = 2"}]},
            },
        )
    # No variant matched
    with pytest.raises(AnchorError, match="no mutation variant"):
        apply_mutation(
            tmp_path,
            {
                "id": "T-NONE",
                "mutation": {"file": "mod.py", "variants": [{"find": "z = 9", "replace": "z = 0"}]},
            },
        )
    # Clean single match succeeds inside temp dir only
    note = apply_mutation(
        tmp_path,
        {
            "id": "T-OK",
            "mutation": {"file": "mod.py", "variants": [{"find": "y = 2", "replace": "y = 99"}]},
        },
    )
    assert "applied" in note
    assert "y = 99" in target.read_text(encoding="utf-8")


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G9")
def test_live_sabotage_sab001_is_caught_in_isolated_copy() -> None:
    defects = {d["id"]: d for d in load_catalog()}
    res = run_defect(defects["SAB-001"])
    assert res["status"] == "caught", f"SAB-001 was NOT caught by the proof suite: {res}"
