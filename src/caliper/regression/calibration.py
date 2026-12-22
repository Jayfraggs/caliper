"""A/A noise calibration and seeded MDE simulation using the real regression engine (T1)."""

from __future__ import annotations

import math
import random
import statistics
import time
from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from caliper.benchmarking.models import MetricDirection
from caliper.benchmarking.statistics import percentile_r7
from caliper.regression.engine import bootstrap_worsening_interval, compute_worsening_pct
from caliper.utils import generate_id, utc_now_iso

DEFAULT_MDE_GRID: tuple[float, ...] = (
    0.5,
    1.0,
    1.5,
    2.0,
    3.0,
    4.0,
    5.0,
    7.5,
    10.0,
    15.0,
    20.0,
    30.0,
    50.0,
)


class MetricNoiseSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER
    pair_count: int = Field(ge=1)
    sample_count: int = Field(ge=1)
    cv_median: float
    aa_abs_diff_median_pct: float
    aa_abs_diff_p95_pct: float
    false_alarm_rates: dict[str, float] = Field(default_factory=dict)
    mde_pct: float | None = None
    power: float = 0.80
    confidence_level: float = 0.95
    assumptions: str = (
        "Bootstrap assumes i.i.d. samples within each run; autocorrelation may widen true CIs."
    )


class CalibrationRecord(BaseModel):
    """Persisted A/A calibration record (schema 1.0) under `.caliper/calibrations/`."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str = Field(default_factory=lambda: generate_id("cal"))
    created_at: str = Field(default_factory=utc_now_iso)
    kind: Literal["benchmark", "machine"] = "benchmark"
    benchmark_name: str
    environment_id: str = "unknown"
    pairs: int = Field(ge=3)
    run_ids: list[str] = Field(default_factory=list)
    machine_label: Literal["quiet", "moderate", "noisy"] | None = None
    metrics: dict[str, MetricNoiseSummary] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)


def machine_noise_label(p95_abs_diff_pct: float) -> Literal["quiet", "moderate", "noisy"]:
    """Classify machine noise from empirical A/A p95 |median diff %|.

    Cutoffs (documented, not universal laws):
    - quiet: <= 3.0%
    - moderate: <= 8.0%
    - noisy: > 8.0%
    """
    if p95_abs_diff_pct <= 3.0:
        return "quiet"
    if p95_abs_diff_pct <= 8.0:
        return "moderate"
    return "noisy"


def minimum_detectable_effect(
    baseline_samples: Sequence[float],
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    power: float = 0.80,
    confidence_level: float = 0.95,
    bootstrap_iterations: int = 200,
    trials: int = 60,
    seed: int = 42,
    grid: Sequence[float] = DEFAULT_MDE_GRID,
) -> float | None:
    """Estimate MDE (%) by seeded simulation using `bootstrap_worsening_interval`.

    Returns the smallest slowdown percentage in `grid` where the CI lower bound
    excludes zero in at least `power` fraction of trials (or None if not reached).
    """
    if len(baseline_samples) < 2:
        return None
    n = len(baseline_samples)
    rng = random.Random(seed)

    for delta_pct in grid:
        factor = (
            1.0 + (delta_pct / 100.0)
            if direction == MetricDirection.LOWER_IS_BETTER
            else max(1e-9, 1.0 - (delta_pct / 100.0))
        )
        detected = 0
        for t in range(trials):
            base_draw = rng.choices(baseline_samples, k=n)
            cand_draw = [v * factor for v in rng.choices(baseline_samples, k=n)]
            ci = bootstrap_worsening_interval(
                base_draw,
                cand_draw,
                direction,
                confidence_level=confidence_level,
                iterations=bootstrap_iterations,
                seed=seed + t,
            )
            if ci.lower_pct > 0.0:
                detected += 1
        if (detected / trials) >= power:
            return float(delta_pct)
    return None


def summarize_aa_pairs(
    metric: str,
    pairs: Sequence[tuple[Sequence[float], Sequence[float]]],
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    thresholds: Sequence[float] = (2.0, 5.0, 10.0),
    power: float = 0.80,
    confidence_level: float = 0.95,
    bootstrap_iterations: int = 200,
    mde_trials: int = 40,
    seed: int = 42,
) -> MetricNoiseSummary:
    """Compute empirical A/A noise floor, false-alarm rates, and MDE for one metric."""
    if not pairs:
        raise ValueError("At least one A/A pair is required.")

    cvs: list[float] = []
    abs_diffs: list[float] = []
    false_alarms: dict[str, int] = {f"{t:g}%": 0 for t in thresholds}

    for idx, (a_samples, b_samples) in enumerate(pairs):
        for s in (a_samples, b_samples):
            if len(s) >= 2:
                mean = statistics.fmean(s)
                if mean > 0:
                    cvs.append(statistics.stdev(s) / mean)
        a_med = percentile_r7(sorted(a_samples), 0.5)
        b_med = percentile_r7(sorted(b_samples), 0.5)
        abs_diffs.append(abs(compute_worsening_pct(a_med, b_med, direction)))

        ci = bootstrap_worsening_interval(
            a_samples,
            b_samples,
            direction,
            confidence_level=confidence_level,
            iterations=bootstrap_iterations,
            seed=seed + idx,
        )
        for t in thresholds:
            if ci.lower_pct > t:
                false_alarms[f"{t:g}%"] += 1

    sorted_diffs = sorted(abs_diffs)
    p95 = percentile_r7(sorted_diffs, 0.95)
    med = percentile_r7(sorted_diffs, 0.5)
    cv_med = percentile_r7(sorted(cvs), 0.5) if cvs else 0.0

    # Estimate MDE using the first A run as the empirical baseline distribution.
    first_a = pairs[0][0]
    mde = minimum_detectable_effect(
        first_a,
        direction=direction,
        power=power,
        confidence_level=confidence_level,
        bootstrap_iterations=bootstrap_iterations,
        trials=mde_trials,
        seed=seed,
    )

    rates = {k: round(v / len(pairs), 4) for k, v in false_alarms.items()}
    return MetricNoiseSummary(
        metric=metric,
        direction=direction,
        pair_count=len(pairs),
        sample_count=len(first_a),
        cv_median=round(cv_med, 4),
        aa_abs_diff_median_pct=round(med, 4),
        aa_abs_diff_p95_pct=round(p95, 4),
        false_alarm_rates=rates,
        mde_pct=mde,
        power=power,
        confidence_level=confidence_level,
    )


def check_budget_vs_mde(
    warning_threshold_pct: float | None,
    fail_threshold_pct: float | None,
    mde_pct: float | None,
) -> list[str]:
    """Warn when budget thresholds are tighter than the detectable effect (never alters verdict)."""
    if mde_pct is None:
        return []
    warnings: list[str] = []
    if warning_threshold_pct is not None and warning_threshold_pct < mde_pct:
        warnings.append(
            f"Budget warning threshold {warning_threshold_pct:g}% is below the detectable "
            f"MDE ({mde_pct:g}%); verdicts near it will mostly be INCONCLUSIVE."
        )
    if fail_threshold_pct is not None and fail_threshold_pct < mde_pct:
        warnings.append(
            f"Budget fail threshold {fail_threshold_pct:g}% is below the detectable "
            f"MDE ({mde_pct:g}%); verdicts near it will mostly be INCONCLUSIVE."
        )
    return warnings


def suggest_budget_yaml(
    benchmark_name: str,
    summary: MetricNoiseSummary,
    *,
    calibration_id: str,
    environment_id: str,
) -> str:
    """Render a conservative starting-point budget YAML from a CalibrationRecord."""
    warn = max(1, math.ceil(summary.aa_abs_diff_p95_pct))
    fail = warn * 2
    lines = [
        f"# Suggested starting-point budget for {benchmark_name}",
        f"# Source calibration: {calibration_id} (env={environment_id})",
        f"# Measured A/A p95 |diff|: {summary.aa_abs_diff_p95_pct:g}%, MDE: {summary.mde_pct}%",
        "budgets:",
        f"  - benchmark: {benchmark_name}",
        f"    metric: {summary.metric}",
        f"    direction: {summary.direction.value}",
        f"    warning_regression_pct: {warn}",
        f"    fail_regression_pct: {fail}",
        "",
    ]
    return "\n".join(lines)


def run_machine_reference_workload(
    *,
    samples: int = 20,
    inner_iters: int = 50_000,
) -> list[float]:
    """Run a tiny deterministic stdlib arithmetic + memory loop; return ms per sample."""
    buf = bytearray(4096)
    out: list[float] = []
    for _ in range(samples):
        t0 = time.perf_counter_ns()
        acc = 0
        for i in range(inner_iters):
            acc = (acc + i * 3) & 0xFFFF
            buf[i & 4095] = acc & 0xFF
        elapsed_ms = (time.perf_counter_ns() - t0) / 1_000_000.0
        out.append(elapsed_ms)
    return out


def format_calibration_summary(record: CalibrationRecord) -> dict[str, Any]:
    """Return a compact JSON-serializable summary dict for CLI output."""
    return record.model_dump(mode="json")
