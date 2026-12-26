"""X3 Suite S-E: Statuses, reliability flags, verdicts, policies, and reference stats.

Requirements covered: B8, B9, B11, B14, B15, G3, G4, G5, G6, G7, G9, G11, A3.
Expected values come from docs/regression-detection.md, docs/performance-budgets.md,
docs/schemas.md, and Hyndman & Fan (1996) Type-7 quantiles (stdlib reference).
"""

from __future__ import annotations

import json
import math
import random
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

    sorted_vals = sorted(samples)
    med = statistics.median(sorted_vals) if n else 0.0
    mean = (math.fsum(samples) / n) if n else 0.0
    std = (
        math.sqrt(max(0.0, math.fsum((x - mean) ** 2 for x in samples) / (n - 1)))
        if n >= 2
        else None
    )
    cv = (std / abs(mean)) if (std is not None and mean != 0.0) else None
    mad = statistics.median(sorted(abs(x - med) for x in samples)) if n >= 2 else None
    q25 = _r7_percentile(sorted_vals, 0.25) if n >= 2 else 0.0
    q75 = _r7_percentile(sorted_vals, 0.75) if n >= 2 else 0.0
    iqr = (q75 - q25) if n >= 2 else None

    def _pval(p: float, min_req: int) -> dict[str, Any]:
        if n >= min_req:
            return {
                "status": "computed",
                "value": _r7_percentile(sorted_vals, p),
                "min_required": min_req,
            }
        return {
            "status": "insufficient_samples_for_percentile",
            "value": None,
            "min_required": min_req,
        }

    median_ci: dict[str, Any] | None = None
    if 10 <= n <= 5000:
        rng = random.Random(42)
        boots = sorted(statistics.median(rng.choices(samples, k=n)) for _ in range(2000))
        median_ci = {
            "level": 0.95,
            "lower": _r7_percentile(boots, 0.025),
            "upper": _r7_percentile(boots, 0.975),
            "method": "bootstrap_percentile_0.95",
            "seed": 42,
            "resamples": 2000,
        }

    out_idx: list[int] = []
    out_vals: list[float] = []
    out_method = "tukey_1.5_iqr"
    if n >= 4 and iqr is not None:
        if iqr > 0.0:
            lo, hi = q25 - 1.5 * iqr, q75 + 1.5 * iqr
            out_idx = [i for i, x in enumerate(samples) if x < lo or x > hi]
        elif mad is not None and mad > 0.0:
            out_method = "modified_z_3.5"
            out_idx = [i for i, x in enumerate(samples) if abs(0.6745 * (x - med) / mad) > 3.5]
        else:
            out_method = "zero_mad_deviation"
            out_idx = [i for i, x in enumerate(samples) if x != med]
        out_vals = [samples[i] for i in out_idx]

    note = "stddev/cv/iqr computed; CIs require n>=10" if 1 < n < 10 else None
    summary_data: dict[str, Any] = {
        "name": metric,
        "count": n,
        "mean": mean,
        "median": med,
        "stddev": std,
        "min": sorted_vals[0] if n else 0.0,
        "max": sorted_vals[-1] if n else 0.0,
        "iqr": iqr,
        "mad": mad,
        "p90": _pval(0.90, 10),
        "p95": _pval(0.95, 20),
        "p99": _pval(0.99, 100),
        "unit": unit,
        "direction": direction,
        "cv": cv,
        "median_ci": median_ci,
        "deterministic": False,
        "outlier_indices": out_idx,
        "outlier_values": out_vals,
        "outlier_method": out_method,
        "note": note,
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
    # Exact threshold boundaries (catches >= vs > mutations SAB-003, SAB-011)
    _write_run(tmp_path, pid, "run-base-flat", samples=[100.0] * 25)
    _write_run(tmp_path, pid, "run-warn-edge", samples=[105.0] * 25)
    _write_run(tmp_path, pid, "run-fail-edge", samples=[110.0] * 25)
    # Zero baseline median (catches SAB-009)
    _write_run(tmp_path, pid, "run-zero-base", samples=[0.0] * 25)
    _write_run(tmp_path, pid, "run-small", samples=[120.0] * 8)
    _write_run(tmp_path, pid, "run-badcorr", samples=[120.0] * 25, correctness_status="failed")

    # D-19: Without a budget, 20% slowdown is at most WARNING (never FAIL);
    # sub-1.0% worsening is absorbed by the practical deadband as PASS.
    _write_run(tmp_path, pid, "run-nb-half", samples=[100.5] * 25)
    _write_run(tmp_path, pid, "run-nb-one", samples=[101.0] * 25)
    code_nb_half, data_nb_half = _compare(tmp_path, "run-base-flat", "run-nb-half", policy="fail")
    assert data_nb_half["results"][0]["verdict"] == "PASS", data_nb_half
    assert code_nb_half == 0
    code_nb_one, data_nb_one = _compare(tmp_path, "run-base-flat", "run-nb-one", policy="fail")
    assert data_nb_one["results"][0]["verdict"] == "WARNING", data_nb_one
    assert code_nb_one == 0
    code_nb, data_nb = _compare(tmp_path, "run-base", "run-fail", policy="fail")
    assert data_nb["results"][0]["verdict"] == "WARNING", data_nb
    assert code_nb == 0

    # Zero baseline median must be BLOCKED (never divide-by-zero or PASS)
    code_zb, data_zb = _compare(tmp_path, "run-zero-base", "run-fail-edge", policy="fail")
    assert data_zb["results"][0]["verdict"] == "BLOCKED", data_zb
    assert code_zb == 7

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

    # Exact boundary checks: +5.0% -> WARNING, +10.0% -> FAIL
    code_we, data_we = _compare(tmp_path, "run-base-flat", "run-warn-edge", policy="warning")
    assert data_we["results"][0]["verdict"] == "WARNING", data_we
    assert code_we == 0
    code_fe, data_fe = _compare(tmp_path, "run-base-flat", "run-fail-edge", policy="fail")
    assert data_fe["results"][0]["verdict"] == "FAIL", data_fe
    assert code_fe == 4

    # Zero baseline median rejected directly (catches SAB-009)
    import subprocess
    import sys

    z_code, z_data = _compare(tmp_path, "run-zero-base", "run-fail", policy="fail")
    assert z_data["results"][0]["verdict"] == "BLOCKED" and z_code == 7, (z_code, z_data)
    z_sp = subprocess.run(
        [
            sys.executable,
            "-c",
            "from caliper.benchmarking.models import MetricDirection; "
            "from caliper.regression.engine import compute_worsening_pct; "
            "compute_worsening_pct(0.0, 100.0, MetricDirection.LOWER_IS_BETTER)",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert z_sp.returncode != 0 and "baseline_median must be > 0" in z_sp.stderr, z_sp.stderr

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

    # High variance straddling 0 and warning threshold -> INCONCLUSIVE (catches SAB-007)
    noisy = [50.0 if i % 2 == 0 else 160.0 for i in range(24)]
    _write_run(tmp_path, pid, "run-noisy", env_id="env-a", samples=noisy)
    _, d_noisy = _compare(tmp_path, "run-ea", "run-noisy", policy="fail")
    assert d_noisy["results"][0]["verdict"] == "INCONCLUSIVE", d_noisy

    # Insufficient baseline and candidate samples -> INCONCLUSIVE (catches SAB-015, SAB-016)
    _write_run(tmp_path, pid, "run-thin-base", env_id="env-a", samples=[100.0] * 12)
    _write_run(tmp_path, pid, "run-thin-cand", env_id="env-a", samples=[150.0] * 12)
    _, d_tb = _compare(tmp_path, "run-thin-base", "run-ea", policy="fail")
    assert d_tb["results"][0]["verdict"] == "INCONCLUSIVE", d_tb
    _, d_tc = _compare(tmp_path, "run-ea", "run-thin-cand", policy="fail")
    assert d_tc["results"][0]["verdict"] == "INCONCLUSIVE", d_tc


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("B8", "B15", "G11")
def test_reference_stats_withholding_reliability_and_profile_rejection(tmp_path: Path) -> None:
    import subprocess
    import sys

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

    # Verify independent reference stats through installed package (catches SAB-002,004,017..022)
    ref_script = """
import json, math
from caliper.benchmarking.statistics import summarize_samples
xs = [float(i) for i in range(1, 21)]
s = summarize_samples("duration_ms", "ms", xs)
assert math.isclose(s.p90.value, 18.1, rel_tol=1e-6), s.p90
assert math.isclose(s.p95.value, 19.05, rel_tol=1e-6), s.p95
exp_sd = math.sqrt(sum((x - 10.5)**2 for x in xs) / 19.0)
assert math.isclose(s.stddev, exp_sd, rel_tol=1e-6), s.stddev
assert math.isclose(s.iqr, 15.25 - 5.75, rel_tol=1e-6), s.iqr
assert s.cv is not None and math.isclose(s.cv, s.stddev / 10.5, rel_tol=1e-6), s.cv
assert s.median_ci is not None and s.median_ci.lower < 10.5 < s.median_ci.upper, s.median_ci
out = summarize_samples("duration_ms", "ms", [10.0, 11.0] * 9 + [50.0, 60.0])
assert out.outlier_method == "tukey_1.5_iqr" and out.outlier_indices == [18, 19], (
    out.outlier_method,
    out.outlier_indices,
)
small = summarize_samples("duration_ms", "ms", [10.0] * 5)
assert small.note is not None and "n>=10" in small.note, small.note
print("REF_STATS_OK")
"""
    sp = subprocess.run(
        [sys.executable, "-c", ref_script],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert sp.returncode == 0 and "REF_STATS_OK" in sp.stdout, f"{sp.stdout}\n{sp.stderr}"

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
