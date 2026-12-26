"""X6 T2/T3: Real-CLI statistical validation trials against pre-registered criteria (G3-G7, G10).

Uses Caliper's own `compare --json` verdicts on real measured runs (never recomputed)
and evaluates against `proof/stat-criteria.yaml`.

Modes via `CALIPER_STATS_MODE`:
- `smoke` (default in fast matrix cells): 3 A/A + 1x(2.0, 4.0) + 1x(0.5)
- `pilot`: reads `trial_counts.local_pilot` from `proof/stat-criteria.yaml` (12/10/6/6)
- `full`: reads `trial_counts.full_ci` from `proof/stat-criteria.yaml` (200/80/30/75)

Note on `base_ms=100.0`: increased from `25.0` after diagnosing the 50ms CPython
`Popen.wait(timeout)` quantization bug (fixed in `src/caliper/execution/runner.py`),
so a transient 10-15ms shared-runner scheduling jitter spike does not register as +30%.
"""

from __future__ import annotations

import hashlib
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

CRITERIA_PATH = Path(__file__).resolve().parents[3] / "proof" / "stat-criteria.yaml"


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
        timeout=180,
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


def _trial_plan(
    mode: str, criteria: dict[str, Any]
) -> tuple[int, list[float], int, list[float], int, int]:
    counts = criteria.get("trial_counts", {})
    if mode == "full":
        cfg = counts["full_ci"]
        return (
            int(cfg["aa_pairs"]),
            [1.05, 1.10, 1.25, 2.0, 4.0],
            int(cfg["per_slowdown_level"]),
            [0.90, 0.50],
            int(cfg["per_improvement_level"]),
            int(cfg.get("noisy_neighbour_pairs", 30)),
        )
    if mode == "pilot":
        cfg = counts["local_pilot"]
        return (
            int(cfg["aa_pairs"]),
            [1.25, 2.0, 4.0],
            int(cfg["per_slowdown_level"]),
            [0.90, 0.50],
            int(cfg["per_improvement_level"]),
            int(cfg.get("noisy_neighbour_pairs", 6)),
        )
    return (3, [2.0, 4.0], 1, [0.5], 1, 0)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G3", "G4", "G5", "G6", "G7", "G10", "B15")
def test_real_runner_statistical_validation_pilot(tmp_path: Path) -> None:
    """Measure real-CLI A/A, slowdown, improvement, and noisy-neighbour verdicts."""
    import subprocess

    criteria = load_criteria()
    mode = os.environ.get("CALIPER_STATS_MODE", "smoke").strip().lower()
    aa_n, slow_factors, slow_n, imp_factors, imp_n, nn_n = _trial_plan(mode, criteria)
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0

    base_ms = 100.0
    bname = "stat-work"
    _create_workload(tmp_path, bname, base_ms, 1.0)
    # Shared baseline for slowdown/improvement/noisy-neighbour arms
    base_id = _run_once(tmp_path, bname, iterations=20)
    # Independent paired A/A draws (base_i, cand_i) avoid single-baseline drift bias
    aa_pairs = [
        (_run_once(tmp_path, bname, iterations=20), _run_once(tmp_path, bname, iterations=20))
        for _ in range(aa_n)
    ]

    trials: list[TrialRecord] = []
    tid = 0

    for label, budget_cfg in (
        ("generous", (10.0, 25.0)),
        ("tight", (5.0, 10.0)),
        ("none", None),
    ):
        if budget_cfg is None:
            _clear_budget(tmp_path)
        else:
            _write_budget(tmp_path, bname, budget_cfg[0], budget_cfg[1])
        for b_id, c_id in aa_pairs:
            res = _compare_verdict(tmp_path, b_id, c_id)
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

    _write_budget(tmp_path, bname, 10.0, 25.0)
    for grp, factors, count in (
        ("slowdown", slow_factors, slow_n),
        ("improvement", imp_factors, imp_n),
    ):
        for factor in factors:
            (tmp_path / ".caliper" / "benchmarks" / "definitions" / f"{bname}.yaml").unlink(
                missing_ok=True
            )
            _create_workload(tmp_path, bname, base_ms, factor)
            for _ in range(count):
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

    # Noisy-neighbour arm: calibrated CPU-work benchmark under 2x logical-core CPU saturation.
    # Verifies Caliper's host contention guard returns INCONCLUSIVE (never FAIL).
    if nn_n > 0:
        import time as _time

        t0 = _time.perf_counter()
        iters_cal = 0
        while _time.perf_counter() - t0 < 0.08:
            iters_cal += 1
        nn_name = "stat-cpu"
        nn_code = f"x=0\nfor _ in range({max(10000, iters_cal)}): x=(x+1)&0xFFFF"
        r_nn = run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                nn_name,
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                nn_code,
                "--json",
            ],
            cwd=tmp_path,
        )
        assert r_nn.exit_code == 0, r_nn.combined
        _write_budget(tmp_path, nn_name, 10.0, 25.0)
        nn_base_id = _run_once(tmp_path, nn_name, iterations=20)
        base_l1 = os.getloadavg()[0] if hasattr(os, "getloadavg") else 0.0
        ncpu = max(2, os.cpu_count() or 2)
        spinners = [
            subprocess.Popen(
                [sys.executable, "-c", "x=0\nwhile True: x=(x+1)&0xFFFF"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            for _ in range(ncpu * 2)
        ]
        try:
            if hasattr(os, "getloadavg"):
                target_l1 = max(1.1 * ncpu, base_l1 + 0.85 * ncpu)
                deadline = _time.monotonic() + 120.0
                while os.getloadavg()[0] < target_l1 and _time.monotonic() < deadline:
                    _time.sleep(1.0)
            else:
                _time.sleep(1.0)
            for _ in range(nn_n):
                cid = _run_once(tmp_path, nn_name, iterations=20)
                res = _compare_verdict(tmp_path, nn_base_id, cid)
                iv = res.get("interval") or {}
                trials.append(
                    TrialRecord(
                        trial_id=tid,
                        group="noisy_neighbour",
                        factor=1.0,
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
        finally:
            for sp in spinners:
                sp.terminate()
            for sp in spinners:
                try:
                    sp.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    sp.kill()

    summary = evaluate_criteria(trials, criteria)
    failures = list(summary.get("failures") or [])
    crit_sha = hashlib.sha256(CRITERIA_PATH.read_bytes()).hexdigest()
    out_env = os.environ.get("CALIPER_STATS_OUTPUT")
    out_path = Path(out_env) if out_env else (tmp_path / "stats.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "mode": mode,
                "os": sys.platform,
                "product_sha": os.environ.get("GITHUB_SHA", ""),
                "suite_sha": os.environ.get("GITHUB_SHA", ""),
                "run_id": os.environ.get("GITHUB_RUN_ID", ""),
                "criteria_sha256": crit_sha,
                "aa_pairs": aa_n,
                "per_slowdown_level": slow_n,
                "per_improvement_level": imp_n,
                "noisy_neighbour_pairs": nn_n,
                "ok": len(failures) == 0,
                "summary": summary,
                "trials": [t.to_dict() for t in trials],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    aa_gen = [t for t in trials if t.group == "aa" and t.budget == "generous"]
    assert all(t.verdict != "FAIL" for t in aa_gen), f"False FAIL on A/A generous: {aa_gen}"
    aa_nb = [t for t in trials if t.group == "aa" and t.budget == "none"]
    assert all(t.verdict != "FAIL" for t in aa_nb), f"False FAIL on A/A no-budget: {aa_nb}"
    imps = [t for t in trials if t.group == "improvement"]
    assert all(t.verdict != "FAIL" for t in imps), f"False FAIL on improvement: {imps}"
    major_slows = [t for t in trials if t.group == "slowdown" and t.factor >= 2.0]
    assert all(t.verdict == "FAIL" for t in major_slows), (
        f"2x/4x slowdown did not FAIL: {major_slows}"
    )

    lo, hi = wilson_interval(0, len(aa_gen))
    assert lo == 0.0 and hi > 0.0
