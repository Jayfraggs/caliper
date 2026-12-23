"""Unit tests proving proof/chaos_invariants.py catches deliberately broken stores (F6, Q4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from proof.chaos_invariants import (
    check_exit_code_documented,
    check_no_false_completed_runs,
    check_no_traceback,
    check_protected_unchanged,
    snapshot_protected_store,
)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "Q4")
def test_invariants_helper_detects_every_violation(tmp_path: Path) -> None:
    cal = tmp_path / ".caliper"
    summ = cal / "benchmarks" / "summaries"
    base = cal / "baselines" / "b"
    hist = cal / "history"
    summ.mkdir(parents=True)
    base.mkdir(parents=True)
    hist.mkdir(parents=True)

    bfile = base / "base-1.json"
    bfile.write_text('{"id": "base-1"}', encoding="utf-8")
    hfile = hist / "events.jsonl"
    hfile.write_text('{"seq": 1}\n', encoding="utf-8")
    sfile = summ / "run-ok.json"
    sfile.write_text(
        json.dumps(
            {
                "status": "completed",
                "sampling_plan": {"measurement_iterations": {"value": 10}},
                "summaries": {"duration_ms": {"count": 10}},
            }
        ),
        encoding="utf-8",
    )

    snap = snapshot_protected_store(tmp_path)
    assert check_protected_unchanged(tmp_path, snap) == []
    assert check_no_false_completed_runs(tmp_path) == []

    # 1. Undocumented exit code
    assert check_exit_code_documented(99)
    assert check_exit_code_documented(0) == []

    # 2. Traceback detection
    assert check_no_traceback("Traceback (most recent call last):\n  File ...")
    assert check_no_traceback("clean error message") == []

    # 3. Modified baseline & truncated history prefix
    bfile.write_text('{"id": "TAMPERED"}', encoding="utf-8")
    hfile.write_text('{"seq": 2}\n', encoding="utf-8")
    errs = check_protected_unchanged(tmp_path, snap)
    assert any("base-1.json" in e for e in errs)
    assert any("events.jsonl" in e for e in errs)

    # 4. Append-only history extension is allowed
    hfile.write_text('{"seq": 1}\n{"seq": 2}\n', encoding="utf-8")
    bfile.write_text('{"id": "base-1"}', encoding="utf-8")
    assert check_protected_unchanged(tmp_path, snap) == []

    # 5. False completed run (count < planned)
    sfile.write_text(
        json.dumps(
            {
                "status": "completed",
                "sampling_plan": {"measurement_iterations": {"value": 20}},
                "summaries": {"duration_ms": {"count": 3}},
            }
        ),
        encoding="utf-8",
    )
    assert check_no_false_completed_runs(tmp_path)
