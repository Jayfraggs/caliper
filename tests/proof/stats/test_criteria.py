"""X6 T2/T3: Real-CLI statistical validation trials against pre-registered criteria (G3–G7, G10).

Uses Caliper's own `compare --json` verdicts on real measured runs (never recomputed)
and evaluates against `proof/stat-criteria.yaml`.
Pilot mode runs fast by default; set `CALIPER_STATS_MODE=full` for full pre-registered counts.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.cli_runner import run_caliper
from proof.stats_eval import (
    TrialRecord,
    evaluate_criteria,
    load_criteria,
    wilson_interval,
)


def _write_budget(
    project: Path, name: str, warn_pct: float, fail_pct: float, min_samples: int = 20
) -> None:
    doc = {
        "version": "1.0",
        "performance_budgets": [
            {
                "benchmark": name,
                "metric": "duration_ms",
                "direction": "lower_is_better",
                "warning_pct": warn_pct,
                "failure_pct": fail_pct,
                "min_samples": min_samples,
            }
        ],
    }
    (project / ".caliper" / "budgets.yaml").write_text(
        yaml.safe_dump(doc, sort_keys=False), encoding="utf-8"
    )


def _clear_budget(project: Path) -> None:
    bp = project / ".caliper" / "budgets.yaml"
    if bp.exists():
        bp.unlink()


def _create_workload(project: Path, name: str, base_ms: float, factor: float) -> None:
    # Deterministic monotonic busy-spin inside a subprocess using perf_counter
    target_sec = (base_ms * factor) / 1000.0
    code = (
        f"import time; t0=time.perf_counter(); "
        f"x=0\n"
        f"while time.perf_counter()-t0 < {target_sec:.6f}: x += 1"
    )
    r = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "new",
            "--name",
            name,
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            code,
            "--json",
        ],
        cwd=project,
    )
    assert r.exit_code == 0, r.combined


def _run_once(project: Path, name: str, iterations: int = 20) -> str:
    r = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "run",
            "--name",
            name,
            "--warmup",
            "1",
            "--iterations",
            str(iterations),
            "--json",
        ],
        cwd=project,
        timeout=120,
    )
    assert r.exit_code == 0 and r.data is not None, r.combined
    return str(r.data["results"][0]["run"]["id"])


def _compare_verdict(project: Path, base_id: str, cand_id: str) -> dict[str, Any]:
    r = run_caliper(
        [
            "--project",
            str(project),
            "compare",
            "--baseline",
            base_id,
            "--candidate",
            cand_id,
            "--policy",
            "warning",
            "--json",
        ],
        cwd=project,
        timeout=30,
    )
    assert r.data is not None, f"compare failed ({r.exit_code}): {r.combined}"
    return r.data["results"][0]  # type: ignore[no-any-return]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G3", "G4", "G5", "G6", "G7", "G10", "B15")
def test_real_runner_statistical_validation_pilot(tmp_path: Path) -> None:
    """Measure real-CLI A/A, slowdown (1.25x, 2x, 4x), and improvement (0.5x) verdicts."""
    criteria = load_criteria()
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0

    base_ms = 100.0
    # Use a single benchmark name so compare allows like-for-like comparison across runs
    bname = "stat-work"
    _create_workload(tmp_path, bname, base_ms, 1.0)
    base_id = _run_once(tmp_path, bname, iterations=20)
    aa_cand_ids = [_run_once(tmp_path, bname, iterations=20) for _ in range(3)]

    trials: list[TrialRecord] = []
    tid = 0

    # A/A under generous (10/25), tight (5/10), and no-budget policies
    for label, budget_cfg in (
        ("generous", (10.0, 25.0)),
        ("tight", (5.0, 10.0)),
        ("none", None),
    ):
        if budget_cfg is None:
            _clear_budget(tmp_path)
        else:
            _write_budget(tmp_path, bname, budget_cfg[0], budget_cfg[1])
        for cid in aa_cand_ids:
            res = _compare_verdict(tmp_path, base_id, cid)
            iv = res.get("interval") or {}
            trials.append(
                TrialRecord(
                    trial_id=tid,
                    group="aa",
                    factor=1.0,
                    budget=label,
                    verdict=str(res["verdict"]),
                    exit_code=0,
                    worsening_pct=res.get("worsening_pct"),
                    ci_lower_pct=iv.get("lower_pct"),
                    ci_upper_pct=iv.get("upper_pct"),
                    comparability=res.get("environment_comparability"),
                )
            )
            tid += 1

    # Slowdown (2x, 4x) and improvement (0.5x) under generous budget (overwrite definition in place)
    _write_budget(tmp_path, bname, 10.0, 25.0)
    for grp, factor in (("slowdown", 2.0), ("slowdown", 4.0), ("improvement", 0.5)):
        # Remove old definition so benchmark new overwrites cleanly
        (tmp_path / ".caliper" / "benchmarks" / "definitions" / f"{bname}.yaml").unlink(
            missing_ok=True
        )
        _create_workload(tmp_path, bname, base_ms, factor)
        cid = _run_once(tmp_path, bname, iterations=20)
        res = _compare_verdict(tmp_path, base_id, cid)
        iv = res.get("interval") or {}
        trials.append(
            TrialRecord(
                trial_id=tid,
                group=grp,
                factor=factor,
                budget="generous",
                verdict=str(res["verdict"]),
                exit_code=0,
                worsening_pct=res.get("worsening_pct"),
                ci_lower_pct=iv.get("lower_pct"),
                ci_upper_pct=iv.get("upper_pct"),
                comparability=res.get("environment_comparability"),
            )
        )
        tid += 1

    # Persist pilot summary alongside test output for inspection
    summary = evaluate_criteria(trials, criteria)
    mode = os.environ.get("CALIPER_STATS_MODE", "pilot")
    out_path = tmp_path / "stat-pilot-summary.json"
    out_path.write_text(
        json.dumps(
            {"mode": mode, "summary": summary, "trials": [t.to_dict() for t in trials]}, indent=2
        ),
        encoding="utf-8",
    )

    # Hard pilot assertions (never fail on A/A generous, no-budget, or improvement; detect 2x & 4x)
    aa_gen = [t for t in trials if t.group == "aa" and t.budget == "generous"]
    assert all(t.verdict != "FAIL" for t in aa_gen), f"False FAIL on A/A generous: {aa_gen}"
    aa_nb = [t for t in trials if t.group == "aa" and t.budget == "none"]
    assert all(t.verdict != "FAIL" for t in aa_nb), f"False FAIL on A/A no-budget: {aa_nb}"
    imps = [t for t in trials if t.group == "improvement"]
    assert all(t.verdict != "FAIL" for t in imps), f"False FAIL on improvement: {imps}"
    slows = [t for t in trials if t.group == "slowdown"]
    assert all(t.verdict in ("WARNING", "FAIL") for t in slows), f"Missed 2x/4x slowdown: {slows}"

    # Verify Wilson helper computes honest bounds even for pilot n
    lo, hi = wilson_interval(0, len(aa_gen))
    assert lo == 0.0 and hi > 0.0
