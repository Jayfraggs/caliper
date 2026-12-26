"""X6 T1: Unit tests verifying Wilson score interval and statistical helpers (G4, G10)."""

from __future__ import annotations

import math

import pytest

from proof.stats_eval import (
    TrialRecord,
    check_dose_response_monotonic,
    evaluate_criteria,
    load_criteria,
    schedule_trials,
    wilson_interval,
)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G4", "G10")
def test_wilson_interval_matches_reference_values() -> None:
    # Reference values verified against standard Wilson 95% score formula (z=1.959963984540054)
    lo0, hi0 = wilson_interval(0, 100)
    assert math.isclose(lo0, 0.0, abs_tol=1e-9)
    assert math.isclose(hi0, 0.036993, abs_tol=1e-5)

    lo50, hi50 = wilson_interval(50, 50)
    assert math.isclose(lo50, 0.928651, abs_tol=1e-5)
    assert math.isclose(hi50, 1.0, abs_tol=1e-9)

    lo75, hi75 = wilson_interval(75, 75)
    assert lo75 >= 0.95 and math.isclose(hi75, 1.0, abs_tol=1e-9)

    lo_mid, hi_mid = wilson_interval(50, 100)
    assert math.isclose(lo_mid, 0.403832, abs_tol=1e-5)
    assert math.isclose(hi_mid, 0.596168, abs_tol=1e-5)

    with pytest.raises(ValueError):
        wilson_interval(-1, 10)
    with pytest.raises(ValueError):
        wilson_interval(11, 10)
    with pytest.raises(ValueError):
        wilson_interval(0, 0)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G10")
def test_scheduler_deterministic_and_dose_response_check() -> None:
    s1 = schedule_trials(
        seed=12345,
        aa_pairs=10,
        per_slowdown_level=4,
        per_improvement_level=2,
        noisy_neighbour_pairs=2,
    )
    s2 = schedule_trials(
        seed=12345,
        aa_pairs=10,
        per_slowdown_level=4,
        per_improvement_level=2,
        noisy_neighbour_pairs=2,
    )
    assert s1 == s2
    assert len(s1) == 10 + (5 * 4) + (2 * 2) + 2

    ok, errs = check_dose_response_monotonic([0.1, 0.25, 0.95, 1.0, 1.0], tolerance=0.05)
    assert ok and not errs
    ok2, errs2 = check_dose_response_monotonic([0.5, 0.2, 0.9, 1.0, 1.0], tolerance=0.05)
    assert not ok2 and errs2

    criteria = load_criteria()
    assert criteria["schema_version"] == "1.0"
    assert criteria["budgets"]["generous"]["failure_pct"] == 25.0


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G4", "G10")
def test_aa_no_budget_strict_diagnostic_preserved() -> None:
    criteria = load_criteria()
    trials = [
        TrialRecord(
            trial_id=i,
            group="aa",
            factor=1.0,
            budget="none",
            verdict="WARNING" if i < 12 else "PASS",
            exit_code=0,
            worsening_pct=0.5 if i < 12 else 0.0,
            ci_lower_pct=0.1 if i < 12 else -0.5,
            ci_upper_pct=0.9 if i < 12 else 0.5,
            comparability="HIGH",
        )
        for i in range(100)
    ]
    summary = evaluate_criteria(trials, criteria)
    # 12% passes amended 0.15 threshold, while strict 0.10 diagnostic honestly reports met=False.
    assert not any("aa_no_budget" in f for f in summary["failures"])
    diag = summary["report_only"]["aa_no_budget_strict_010"]
    assert diag["threshold"] == 0.10
    assert diag["k"] == 12 and diag["n"] == 100
    assert diag["met"] is False
    assert diag["known_limitation"]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G4", "G10")
def test_noisy_neighbour_exceed_quiet_aa_enforced() -> None:
    criteria = load_criteria()

    def _mk(tid: int, grp: str, verdict: str) -> TrialRecord:
        return TrialRecord(
            trial_id=tid,
            group=grp,
            factor=1.0,
            budget="generous",
            verdict=verdict,
            exit_code=0,
            worsening_pct=0.0,
            ci_lower_pct=-1.0,
            ci_upper_pct=1.0,
            comparability="different" if grp == "noisy_neighbour" else "compatible",
        )

    # Fails when noisy_neighbour inc/warn rate (0/10) <= quiet A/A rate (0/10)
    bad = [_mk(i, "aa", "PASS") for i in range(10)] + [
        _mk(10 + i, "noisy_neighbour", "PASS") for i in range(10)
    ]
    s_bad = evaluate_criteria(bad, criteria)
    assert any("noisy_neighbour inconclusive/warning rate" in f for f in s_bad["failures"])

    # Passes when noisy_neighbour produces INCONCLUSIVE > quiet A/A (and 0 FAIL)
    good = [_mk(i, "aa", "PASS") for i in range(100)] + [
        _mk(100 + i, "noisy_neighbour", "INCONCLUSIVE") for i in range(75)
    ]
    s_good = evaluate_criteria(good, criteria)
    assert not any("noisy_neighbour" in f for f in s_good["failures"])
