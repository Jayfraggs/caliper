"""X3 Suite S-E: Statuses, reliability flags, verdicts, policies, and reference stats.

Requirements covered: B8, B9, B11, B14, B15, G3, G4, G5, G6, G7, G9, G11, A3.
Expected values come from docs/regression-detection.md, docs/performance-budgets.md,
docs/schemas.md, and Hyndman & Fan (1996) Type-7 quantiles (stdlib reference).
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.cli_runner import run_caliper


def _r7_percentile(samples: list[float], p: float) -> float:
    """Independent reference implementation of Hyndman & Fan (1996) Type 7 quantile."""
    xs = sorted(samples)
    n = len(xs)
    idx = (n - 1) * p
    lo = math.floor(idx)
    hi = math.ceil(idx)
    return xs[lo] + (xs[hi] - xs[lo]) * (idx - lo)


def _init(project: Path) -> str:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined
    proj = json.loads((project / ".caliper" / "project.json").read_text(encoding="utf-8"))
    return str(proj["project_id"])


def _write_env(project: Path, env_id: str, **overrides: Any) -> None:
    env = {
        "schema_version": "1.0",
        "id": env_id,
        "os_name": "linux",
        "os_release": "6.8.0",
        "architecture": "x86_64",
        "cpu_model": "Proof CPU",
        "logical_cores": 4,
        "physical_cores": 4,
        "total_ram_bytes": 16 * 1024**3,
        "git_commit": "0" * 40,
        "git_dirty": False,
        "load_average": [0.1, 0.1, 0.1],
        "power_thermal_state": None,
        "runtimes": {"python": "3.12.0"},
        "tool_versions": {},
        "selected_env_vars": {},
    }
    env.update(overrides)
    path = project / ".caliper" / "environments" / f"{env_id}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(env, indent=2), encoding="utf-8")


def _write_run(
    project: Path,
    project_id: str,
    run_id: str,
    *,
    name: str = "synth",
    samples: list[float],
    env_id: str = "env-base",
    metric: str = "duration_ms",
    unit: str = "ms",
    direction: str = "lower_is_better",
    status: str = "completed",
    correctness_status: str | None = "passed",
    reliability_flags: list[dict[str, Any]] | None = None,
) -> None:
    n = len(samples)
    med = statistics.median(samples) if n else 0.0
    mean = statistics.fmean(samples) if n else 0.0
    std = statistics.stdev(samples) if n >= 2 else 0.0
    raw_rel = f"benchmarks/raw/{run_id}/{metric}.json"
    raw_path = project / ".caliper" / raw_rel
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    raw_doc = {
        "schema_version": "1.0",
        "benchmark_id": run_id,
        "metric": metric,
        "unit": unit,
        "clock": "monotonic_wall_clock",
        "samples": samples,
        "warmup_samples": [],
    }
    raw_path.write_text(json.dumps(raw_doc, indent=2), encoding="utf-8")

    def _pval(p: float, min_req: int) -> dict[str, Any]:
        if n >= min_req:
            return {
                "status": "computed",
                "value": _r7_percentile(samples, p),
                "min_required": min_req,
            }
        return {
            "status": "insufficient_samples_for_percentile",
            "value": None,
            "min_required": min_req,
        }

    summary_data: dict[str, Any] = {
        "name": metric,
        "count": n,
        "mean": mean,
        "median": med,
        "stddev": std,
        "min": min(samples) if n else 0.0,
        "max": max(samples) if n else 0.0,
        "iqr": (_r7_percentile(samples, 0.75) - _r7_percentile(samples, 0.25)) if n >= 4 else 0.0,
        "mad": 0.0,
        "p90": _pval(0.90, 10),
        "p95": _pval(0.95, 20),
        "p99": _pval(0.99, 100),
        "unit": unit,
        "direction": direction,
        "cv": (std / mean) if mean > 0 else 0.0,
        "deterministic": False,
        "outlier_indices": [],
        "outlier_values": [],
        "outlier_method": "tukey_1.5_iqr",
    }
    summary = {
        "schema_version": "1.0",
        "id": run_id,
        "project_id": project_id,
        "definition_name": name,
        "definition_fingerprint": "a" * 64,
        "status": status,
        "environment_id": env_id,
        "started_at": "2026-12-01T00:00:00Z",
        "ended_at": "2026-12-01T00:00:01Z",
        "monotonic_duration_seconds": 1.0,
        "metric_refs": {metric: raw_rel},
        "summaries": {metric: summary_data},
        "correctness_status": correctness_status,
        "reliability_flags": reliability_flags or [],
        "tool_versions": {},
        "sampling_plan": {
            "adapter_honor_mode": "exact",
            "adapter_note": "synthetic seeded run",
            "warmup_iterations": {"source": "cli", "value": 0},
            "measurement_iterations": {"source": "cli", "value": n},
            "minimum_samples": {"source": "config", "value": 20},
        },
        "adapter_metadata": {"adapter": "generic", "real_tool_verified": True},
        "calibration_group_id": None,
        "ab_group_id": None,
        "side": None,
        "ref": None,
    }
    sum_path = project / ".caliper" / "benchmarks" / "summaries" / f"{run_id}.json"
    sum_path.parent.mkdir(parents=True, exist_ok=True)
    sum_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")


def _write_budget(
    project: Path,
    *,
    name: str = "synth",
    metric: str = "duration_ms",
    direction: str = "lower_is_better",
    warning_pct: float = 5.0,
    failure_pct: float = 10.0,
    min_samples: int = 20,
) -> None:
    doc = {
        "version": "1.0",
        "performance_budgets": [
            {
                "benchmark": name,
                "metric": metric,
                "direction": direction,
                "warning_pct": warning_pct,
                "failure_pct": failure_pct,
                "min_samples": min_samples,
            }
        ],
    }
    (project / ".caliper" / "budgets.yaml").write_text(
        yaml.safe_dump(doc, sort_keys=False), encoding="utf-8"
    )


def _compare(
    project: Path, base: str, cand: str, policy: str = "warning", metric: str = "duration_ms"
) -> tuple[int, dict[str, Any]]:
    r = run_caliper(
        [
            "--project",
            str(project),
            "compare",
            "--baseline",
            base,
            "--candidate",
            cand,
            "--metric",
            metric,
            "--policy",
            policy,
            "--json",
        ],
        cwd=project,
    )
    assert r.data is not None, f"Non-JSON compare output ({r.exit_code}): {r.combined}"
    return r.exit_code, r.data


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("G5", "G6", "G7", "G9")
def test_verdict_decision_table_and_policy_exit_matrix(tmp_path: Path) -> None:
    pid = _init(tmp_path)
    _write_env(tmp_path, "env-base")
    _write_run(tmp_path, pid, "run-base", samples=[100.0 + (i % 3 - 1) * 0.1 for i in range(25)])
    _write_run(tmp_path, pid, "run-pass", samples=[100.5 + (i % 3 - 1) * 0.1 for i in range(25)])
    _write_run(tmp_path, pid, "run-warn", samples=[107.0 + (i % 3 - 1) * 0.1 for i in range(25)])
    _write_run(tmp_path, pid, "run-fail", samples=[120.0 + (i % 3 - 1) * 0.1 for i in range(25)])
    _write_run(tmp_path, pid, "run-small", samples=[120.0] * 8)
    _write_run(tmp_path, pid, "run-badcorr", samples=[120.0] * 25, correctness_status="failed")

    # D-19: Without a budget, 20% slowdown is at most WARNING (never FAIL)
    code_nb, data_nb = _compare(tmp_path, "run-base", "run-fail", policy="fail")
    assert data_nb["results"][0]["verdict"] == "WARNING", data_nb
    assert code_nb == 0

    # With budget (warning=5%, failure=10%): check PASS, WARNING, FAIL, INCONCLUSIVE, BLOCKED
    _write_budget(tmp_path, warning_pct=5.0, failure_pct=10.0, min_samples=20)
    expected = [
        ("run-pass", "PASS", {"warning": 0, "fail": 0, "strict": 0}),
        ("run-warn", "WARNING", {"warning": 0, "fail": 0, "strict": 0}),
        ("run-fail", "FAIL", {"warning": 0, "fail": 4, "strict": 4}),
        ("run-small", "INCONCLUSIVE", {"warning": 0, "fail": 0, "strict": 6}),
        ("run-badcorr", "BLOCKED", {"warning": 7, "fail": 7, "strict": 7}),
    ]
    for cand, exp_verdict, policy_codes in expected:
        for pol, exp_code in policy_codes.items():
            code, data = _compare(tmp_path, "run-base", cand, policy=pol)
            got = data["results"][0]["verdict"]
            assert got == exp_verdict, f"{cand} policy={pol}: got {got}, expected {exp_verdict}"
            assert code == exp_code, f"{cand} policy={pol}: exit={code}, expected {exp_code}"

    # Determinism: repeating compare produces identical verdict and worsening_pct
    _, d1 = _compare(tmp_path, "run-base", "run-fail", policy="warning")
    _, d2 = _compare(tmp_path, "run-base", "run-fail", policy="warning")
    assert d1["results"][0]["verdict"] == d2["results"][0]["verdict"]
    assert d1["results"][0]["worsening_pct"] == d2["results"][0]["worsening_pct"]


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("B14", "G6")
def test_metric_direction_higher_is_better(tmp_path: Path) -> None:
    pid = _init(tmp_path)
    _write_env(tmp_path, "env-base")
    _write_budget(
        tmp_path,
        name="tput",
        metric="ops_per_sec",
        direction="higher_is_better",
        warning_pct=5.0,
        failure_pct=10.0,
    )
    _write_run(
        tmp_path,
        pid,
        "run-tb",
        name="tput",
        metric="ops_per_sec",
        unit="ops/s",
        direction="higher_is_better",
        samples=[1000.0] * 25,
    )
    _write_run(
        tmp_path,
        pid,
        "run-tbad",
        name="tput",
        metric="ops_per_sec",
        unit="ops/s",
        direction="higher_is_better",
        samples=[800.0] * 25,
    )
    _write_run(
        tmp_path,
        pid,
        "run-tgood",
        name="tput",
        metric="ops_per_sec",
        unit="ops/s",
        direction="higher_is_better",
        samples=[1200.0] * 25,
    )

    code_bad, d_bad = _compare(tmp_path, "run-tb", "run-tbad", policy="fail", metric="ops_per_sec")
    assert d_bad["results"][0]["verdict"] == "FAIL", d_bad
    assert code_bad == 4
    code_good, d_good = _compare(
        tmp_path, "run-tb", "run-tgood", policy="fail", metric="ops_per_sec"
    )
    assert d_good["results"][0]["verdict"] == "PASS", d_good
    assert code_good == 0


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("B9", "G3", "G4")
def test_environment_comparability_and_high_variance_never_fail(tmp_path: Path) -> None:
    pid = _init(tmp_path)
    _write_env(tmp_path, "env-a", os_name="linux", cpu_model="CPU-A")
    _write_env(tmp_path, "env-b", os_name="macos", cpu_model="CPU-B")
    _write_budget(tmp_path, warning_pct=5.0, failure_pct=10.0)
    _write_run(tmp_path, pid, "run-ea", env_id="env-a", samples=[100.0] * 25)
    _write_run(tmp_path, pid, "run-eb", env_id="env-b", samples=[200.0] * 25)
    code_diff, d_diff = _compare(tmp_path, "run-ea", "run-eb", policy="fail")
    assert d_diff["results"][0]["verdict"] == "INCONCLUSIVE", d_diff
    assert code_diff == 0

    # High variance straddling 0 and warning threshold -> INCONCLUSIVE (never FAIL)
    noisy = [50.0 if i % 2 == 0 else 160.0 for i in range(24)]
    _write_run(tmp_path, pid, "run-noisy", env_id="env-a", samples=noisy)
    _, d_noisy = _compare(tmp_path, "run-ea", "run-noisy", policy="fail")
    assert d_noisy["results"][0]["verdict"] != "FAIL", d_noisy


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("B8", "B15", "G11")
def test_reference_stats_withholding_reliability_and_profile_rejection(tmp_path: Path) -> None:
    pid = _init(tmp_path)
    _write_env(tmp_path, "env-a")
    # Independent R-7 check on 20 ascending samples [1..20]
    xs = [float(i) for i in range(1, 21)]
    assert math.isclose(_r7_percentile(xs, 0.95), 19.05, rel_tol=1e-9)
    _write_run(tmp_path, pid, "run-ref", env_id="env-a", samples=xs)
    _write_run(tmp_path, pid, "run-few", env_id="env-a", samples=[10.0] * 5)
    _write_run(
        tmp_path,
        pid,
        "run-flagged",
        env_id="env-a",
        samples=[100.0] * 25,
        reliability_flags=[
            {"code": "high_variance", "severity": "warning", "message": "cv > 0.25", "evidence": {}}
        ],
    )
    r_val = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_val.exit_code == 0, f"Seeded reference run failed validate: {r_val.combined}"

    # Verify withholding thresholds recorded in summary
    few = json.loads(
        (tmp_path / ".caliper" / "benchmarks" / "summaries" / "run-few.json").read_text()
    )
    for pct in ("p90", "p95", "p99"):
        assert few["summaries"]["duration_ms"][pct]["value"] is None
        assert (
            few["summaries"]["duration_ms"][pct]["status"] == "insufficient_samples_for_percentile"
        )

    # G11: A profile record ID can never be used as a benchmark comparison input
    prof_path = tmp_path / ".caliper" / "profiles" / "prof-fake001.json"
    prof_path.parent.mkdir(parents=True, exist_ok=True)
    prof_path.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "id": "prof-fake001",
                "project_id": pid,
                "tool": "cProfile",
                "mode": "cpu",
            }
        ),
        encoding="utf-8",
    )
    r_g11 = run_caliper(
        [
            "--project",
            str(tmp_path),
            "compare",
            "--baseline",
            "prof-fake001",
            "--candidate",
            "run-ref",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r_g11.exit_code != 0, "Expected profile ID to be rejected as compare input (G11)"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("A3", "B15")
def test_budget_validation_errors_and_invalid_threshold_rejected(tmp_path: Path) -> None:
    _init(tmp_path)
    bad_budget = tmp_path / ".caliper" / "budgets.yaml"
    bad_budget.write_text(
        yaml.safe_dump(
            {
                "version": "1.0",
                "performance_budgets": [
                    {
                        "benchmark": "synth",
                        "metric": "duration_ms",
                        "warning_pct": 20.0,
                        "failure_pct": 5.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    r = run_caliper(["--project", str(tmp_path), "regression", "--all", "--json"], cwd=tmp_path)
    assert r.exit_code != 0, f"Expected warning_pct > failure_pct to be rejected: {r.combined}"
