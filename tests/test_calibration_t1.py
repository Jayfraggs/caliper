"""Tests for T1: A/A noise calibration, seeded MDE simulation, budget suggest, and warnings."""

from __future__ import annotations

import json
import random
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app
from caliper.regression.calibration import (
    check_budget_vs_mde,
    machine_noise_label,
    minimum_detectable_effect,
    suggest_budget_yaml,
    summarize_aa_pairs,
)

runner = CliRunner()


def test_mde_monotonicity_across_noise_and_sample_size() -> None:
    def _gen(cv: float, n: int, seed: int) -> list[float]:
        rng = random.Random(seed)
        return [100.0 + rng.gauss(0.0, 100.0 * cv) for _ in range(n)]

    mde_low_noise = minimum_detectable_effect(
        _gen(0.01, 25, 1), trials=40, bootstrap_iterations=150
    )
    mde_high_noise = minimum_detectable_effect(
        _gen(0.08, 25, 1), trials=40, bootstrap_iterations=150
    )
    assert mde_low_noise is not None and mde_high_noise is not None
    assert mde_high_noise > mde_low_noise

    mde_small_n = minimum_detectable_effect(_gen(0.03, 15, 2), trials=40, bootstrap_iterations=150)
    mde_large_n = minimum_detectable_effect(_gen(0.03, 50, 2), trials=40, bootstrap_iterations=150)
    assert mde_small_n is not None and mde_large_n is not None
    assert mde_small_n >= mde_large_n


def test_budget_vs_mde_and_machine_labels() -> None:
    assert machine_noise_label(1.5) == "quiet"
    assert machine_noise_label(5.0) == "moderate"
    assert machine_noise_label(12.0) == "noisy"

    warns = check_budget_vs_mde(warning_threshold_pct=2.0, fail_threshold_pct=3.0, mde_pct=4.5)
    assert len(warns) == 2
    assert "INCONCLUSIVE" in warns[0]
    assert (
        check_budget_vs_mde(warning_threshold_pct=5.0, fail_threshold_pct=10.0, mde_pct=4.5) == []
    )


def test_summarize_aa_pairs_and_suggest_yaml() -> None:
    rng = random.Random(7)
    pairs = [
        (
            [10.0 + rng.gauss(0.0, 0.2) for _ in range(20)],
            [10.0 + rng.gauss(0.0, 0.2) for _ in range(20)],
        )
        for _ in range(3)
    ]
    summary = summarize_aa_pairs("duration_ms", pairs, mde_trials=30, bootstrap_iterations=100)
    assert summary.pair_count == 3
    assert summary.aa_abs_diff_p95_pct >= summary.aa_abs_diff_median_pct
    assert "2%" in summary.false_alarm_rates

    yml = suggest_budget_yaml(
        "demo-bench", summary, calibration_id="cal-test", environment_id="env-test"
    )
    assert "demo-bench" in yml
    assert "warning_regression_pct:" in yml
    assert "fail_regression_pct:" in yml


def test_cli_calibrate_machine_and_budget_suggest_safe_write(tmp_path: Path) -> None:
    # Without --yes, calibrate refuses non-interactive execution.
    denied = runner.invoke(app, ["--project", str(tmp_path), "calibrate", "--machine"])
    assert denied.exit_code == 7

    # --dry-run succeeds without running.
    dry = runner.invoke(
        app, ["--project", str(tmp_path), "calibrate", "--machine", "--pairs", "3", "--dry-run"]
    )
    assert dry.exit_code == 0

    # Real machine calibration with --yes writes CalibrationRecord.
    res = runner.invoke(
        app,
        ["--project", str(tmp_path), "calibrate", "--machine", "--pairs", "3", "--yes", "--json"],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["ok"] is True
    cal = data["calibration"]
    assert cal["machine_label"] in {"quiet", "moderate", "noisy"}
    assert (tmp_path / ".caliper" / "calibrations" / f"{cal['id']}.json").is_file()

    # budget suggest prints YAML without writing.
    sug = runner.invoke(
        app, ["--project", str(tmp_path), "budget", "suggest", "--benchmark", "machine-reference"]
    )
    assert sug.exit_code == 0
    assert "warning_regression_pct:" in sug.stdout
    assert not (tmp_path / ".caliper" / "budgets.yaml").exists()

    # --write creates file once, then refuses to overwrite.
    w1 = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "budget",
            "suggest",
            "--benchmark",
            "machine-reference",
            "--write",
        ],
    )
    assert w1.exit_code == 0
    assert (tmp_path / ".caliper" / "budgets.yaml").is_file()

    w2 = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "budget",
            "suggest",
            "--benchmark",
            "machine-reference",
            "--write",
        ],
    )
    assert w2.exit_code == 2
