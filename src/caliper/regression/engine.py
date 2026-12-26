"""Regression evaluation engine, bootstrap intervals, and verdict/policy mapping."""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

from caliper.benchmarking.models import (
    BenchmarkRun,
    BenchmarkStatus,
    MetricDirection,
)
from caliper.benchmarking.statistics import percentile_r7
from caliper.environment.comparability import EnvironmentComparison
from caliper.models import ExitCode
from caliper.regression.models import (
    ChangeInterval,
    PerformanceBudget,
    RegressionPolicy,
    RegressionResult,
    Verdict,
    VerdictConfidence,
)
from caliper.storage import JsonStorage
from caliper.utils import generate_id, utc_now_iso

# Minimum practical worsening (%) required to emit a D-19 no-budget WARNING.
# Avoids noisy WARNINGs from sub-1% micro-drift when within-run variance is tight.
NO_BUDGET_DEADBAND_PCT = 1.0


def compute_worsening_pct(
    baseline_median: float,
    candidate_median: float,
    direction: MetricDirection,
) -> float:
    """Return positive percentage when candidate is worse than baseline."""
    if baseline_median <= 0.0:
        raise ValueError(f"baseline_median must be > 0, got {baseline_median}")
    if direction == MetricDirection.LOWER_IS_BETTER:
        return ((candidate_median - baseline_median) / baseline_median) * 100.0
    return ((baseline_median - candidate_median) / baseline_median) * 100.0


def bootstrap_worsening_interval(
    baseline_samples: Sequence[float],
    candidate_samples: Sequence[float],
    direction: MetricDirection,
    *,
    confidence_level: float = 0.95,
    iterations: int = 2000,
    seed: int = 42,
) -> ChangeInterval:
    """Compute a seeded two-sample bootstrap confidence interval for median worsening %."""
    if not baseline_samples or not candidate_samples:
        raise ValueError("Both baseline_samples and candidate_samples must be non-empty.")

    base_sorted = sorted(baseline_samples)
    cand_sorted = sorted(candidate_samples)
    base_med = percentile_r7(base_sorted, 0.5)
    cand_med = percentile_r7(cand_sorted, 0.5)
    point_pct = compute_worsening_pct(base_med, cand_med, direction)

    rng = random.Random(seed)
    n_base = len(baseline_samples)
    n_cand = len(candidate_samples)
    boot_worsening: list[float] = []

    for _ in range(iterations):
        b_resamp = sorted(rng.choices(baseline_samples, k=n_base))
        c_resamp = sorted(rng.choices(candidate_samples, k=n_cand))
        b_m = percentile_r7(b_resamp, 0.5)
        c_m = percentile_r7(c_resamp, 0.5)
        if b_m <= 0.0:
            continue
        boot_worsening.append(compute_worsening_pct(b_m, c_m, direction))

    if not boot_worsening:
        return ChangeInterval(
            lower_pct=point_pct,
            point_pct=point_pct,
            upper_pct=point_pct,
            confidence_level=confidence_level,
            iterations=iterations,
            seed=seed,
        )

    boot_worsening.sort()
    alpha = 1.0 - confidence_level
    lower_pct = percentile_r7(boot_worsening, alpha / 2.0)
    upper_pct = percentile_r7(boot_worsening, 1.0 - alpha / 2.0)
    return ChangeInterval(
        lower_pct=round(lower_pct, 4),
        point_pct=round(point_pct, 4),
        upper_pct=round(upper_pct, 4),
        confidence_level=confidence_level,
        iterations=iterations,
        seed=seed,
    )


def evaluate_regression(
    baseline_run: BenchmarkRun,
    candidate_run: BenchmarkRun,
    metric: str,
    baseline_samples: Sequence[float],
    candidate_samples: Sequence[float],
    *,
    budget: PerformanceBudget | None = None,
    env_comparison: EnvironmentComparison | None = None,
    compare_environment: bool = True,
    require_correctness_tests: bool = True,
    confidence_level: float = 0.95,
    minimum_samples: int = 20,
    bootstrap_iterations: int = 2000,
    seed: int = 42,
) -> RegressionResult:
    """Evaluate candidate vs baseline for a single metric and return a structured verdict."""
    now = datetime.now(UTC)
    env_status = env_comparison.status if env_comparison is not None else "unknown"
    reasons: list[str] = []

    base_summary = baseline_run.summaries.get(metric)
    cand_summary = candidate_run.summaries.get(metric)
    direction = (
        base_summary.direction
        if base_summary is not None
        else (
            cand_summary.direction if cand_summary is not None else MetricDirection.LOWER_IS_BETTER
        )
    )
    base_med = base_summary.median if (base_summary and base_summary.median is not None) else 0.0
    cand_med = cand_summary.median if (cand_summary and cand_summary.median is not None) else 0.0

    # --- 1. BLOCKED checks (like-for-like & validity) ---
    if baseline_run.definition_name != candidate_run.definition_name:
        reasons.append(
            f"Benchmark mismatch: baseline is '{baseline_run.definition_name}' "
            f"but candidate is '{candidate_run.definition_name}'."
        )
    if baseline_run.status != BenchmarkStatus.COMPLETED:
        reasons.append(
            f"Baseline run status is '{baseline_run.status.value}', expected 'completed'."
        )
    if candidate_run.status != BenchmarkStatus.COMPLETED:
        reasons.append(
            f"Candidate run status is '{candidate_run.status.value}', expected 'completed'."
        )
    if require_correctness_tests:
        if baseline_run.correctness_status == "failed":
            reasons.append("Baseline run failed correctness tests.")
        if candidate_run.correctness_status == "failed":
            reasons.append("Candidate run failed correctness tests.")
    if base_summary is None:
        reasons.append(f"Metric '{metric}' missing from baseline run.")
    if cand_summary is None:
        reasons.append(f"Metric '{metric}' missing from candidate run.")
    if base_summary is not None and cand_summary is not None:
        if base_summary.direction != cand_summary.direction:
            reasons.append(
                f"Metric direction mismatch for '{metric}': "
                f"{base_summary.direction.value} vs {cand_summary.direction.value}."
            )
        if base_summary.median is None or base_summary.median <= 0.0:
            reasons.append(f"Baseline median for '{metric}' is missing or <= 0.")
        if cand_summary.median is None:
            reasons.append(f"Candidate median for '{metric}' is missing.")
    for flag in baseline_run.reliability_flags:
        if flag.severity == "blocking":
            reasons.append(f"Baseline blocking reliability flag: {flag.code} ({flag.message}).")
    for flag in candidate_run.reliability_flags:
        if flag.severity == "blocking":
            reasons.append(f"Candidate blocking reliability flag: {flag.code} ({flag.message}).")

    if reasons:
        return RegressionResult(
            benchmark=candidate_run.definition_name,
            metric=metric,
            direction=direction,
            baseline_id=baseline_run.id,
            candidate_id=candidate_run.id,
            baseline_median=base_med,
            candidate_median=cand_med,
            baseline_samples=len(baseline_samples),
            candidate_samples=len(candidate_samples),
            worsening_pct=None,
            interval=None,
            budget=budget,
            environment_comparability=env_status,
            verdict=Verdict.BLOCKED,
            confidence=VerdictConfidence.HIGH,
            reasons=reasons,
            evaluated_at=now,
        )

    # --- 1b. Deterministic comparison (T3: size/artifact budgets with warning_abs/failure_abs) ---
    is_det = bool(
        (base_summary is not None and base_summary.deterministic)
        or (cand_summary is not None and cand_summary.deterministic)
        or (
            budget is not None
            and (budget.warning_abs is not None or budget.failure_abs is not None)
        )
    )
    if is_det:
        from caliper.benchmarking.size_adapter import evaluate_deterministic_comparison

        det = evaluate_deterministic_comparison(
            base_med,
            cand_med,
            direction=direction,
            warning_pct=budget.warning_pct if budget is not None else None,
            fail_pct=budget.failure_pct if budget is not None else None,
            warning_abs=budget.warning_abs if budget is not None else None,
            fail_abs=budget.failure_abs if budget is not None else None,
        )
        verdict_map = {
            "PASS": Verdict.PASS,
            "WARNING": Verdict.WARNING,
            "FAIL": Verdict.FAIL,
        }
        return RegressionResult(
            benchmark=candidate_run.definition_name,
            metric=metric,
            direction=direction,
            baseline_id=baseline_run.id,
            candidate_id=candidate_run.id,
            baseline_median=base_med,
            candidate_median=cand_med,
            baseline_samples=len(baseline_samples),
            candidate_samples=len(candidate_samples),
            worsening_pct=det.get("delta_pct"),
            interval=None,
            budget=budget,
            environment_comparability=env_status,
            verdict=verdict_map.get(str(det.get("verdict", "PASS")), Verdict.PASS),
            confidence=VerdictConfidence.HIGH,
            reasons=[str(r) for r in det.get("reasons", [])]
            or [f"Deterministic comparison: {det.get('verdict')}."],
            evaluated_at=now,
        )

    # Compute point estimate & bootstrap interval when samples exist
    interval: ChangeInterval | None = None
    worsening_pct: float | None = None
    if baseline_samples and candidate_samples:
        interval = bootstrap_worsening_interval(
            baseline_samples,
            candidate_samples,
            direction,
            confidence_level=confidence_level,
            iterations=bootstrap_iterations,
            seed=seed,
        )
        worsening_pct = interval.point_pct
    else:
        worsening_pct = round(compute_worsening_pct(base_med, cand_med, direction), 4)

    # --- 2. INCONCLUSIVE checks ---
    inconclusive_reasons: list[str] = []
    if compare_environment and env_status in ("different", "unknown"):
        inconclusive_reasons.append(
            f"Environment comparability is '{env_status}'; cannot safely assert regression."
        )

    required_samples = budget.min_samples if budget is not None else minimum_samples
    if len(baseline_samples) < required_samples:
        inconclusive_reasons.append(
            f"Baseline has {len(baseline_samples)} samples (< minimum {required_samples})."
        )
    if len(candidate_samples) < required_samples:
        inconclusive_reasons.append(
            f"Candidate has {len(candidate_samples)} samples (< minimum {required_samples})."
        )
    if inconclusive_reasons:
        return RegressionResult(
            benchmark=candidate_run.definition_name,
            metric=metric,
            direction=direction,
            baseline_id=baseline_run.id,
            candidate_id=candidate_run.id,
            baseline_median=base_med,
            candidate_median=cand_med,
            baseline_samples=len(baseline_samples),
            candidate_samples=len(candidate_samples),
            worsening_pct=worsening_pct,
            interval=interval,
            budget=budget,
            environment_comparability=env_status,
            verdict=Verdict.INCONCLUSIVE,
            confidence=VerdictConfidence.LOW,
            reasons=inconclusive_reasons,
            evaluated_at=now,
        )

    assert interval is not None
    assert worsening_pct is not None

    # --- 2b. No-budget comparison (D-19: at most WARNING when >= deadband and CI > 0) ---
    if budget is None:
        target_label = f"({candidate_run.definition_name}, {metric})"
        if interval.lower_pct > 0.0 and worsening_pct >= NO_BUDGET_DEADBAND_PCT:
            nb_verdict = Verdict.WARNING
            nb_confidence = VerdictConfidence.MEDIUM
            nb_reason = (
                f"No performance budget configured for {target_label}; "
                f"CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%] excludes 0% "
                "in the worsening direction, so verdict is capped at WARNING (D-19)."
            )
        elif interval.lower_pct > 0.0:
            nb_verdict = Verdict.PASS
            nb_confidence = VerdictConfidence.LOW
            nb_reason = (
                f"No performance budget configured for {target_label}; "
                f"CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%] excludes 0% "
                f"in the worsening direction, but change ({worsening_pct:+.2f}%) is within "
                f"the {NO_BUDGET_DEADBAND_PCT:.1f}% no-budget deadband (D-19)."
            )
        elif interval.upper_pct < 0.0:
            nb_verdict = Verdict.PASS
            nb_confidence = VerdictConfidence.MEDIUM
            nb_reason = (
                f"No performance budget configured for {target_label}; "
                f"CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%] excludes 0% "
                "in the improvement direction."
            )
        else:
            nb_verdict = Verdict.PASS
            nb_confidence = VerdictConfidence.LOW
            nb_reason = (
                f"No performance budget configured for {target_label}; "
                "no statistically supported change was found "
                f"(CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%])."
            )
        return RegressionResult(
            benchmark=candidate_run.definition_name,
            metric=metric,
            direction=direction,
            baseline_id=baseline_run.id,
            candidate_id=candidate_run.id,
            baseline_median=base_med,
            candidate_median=cand_med,
            baseline_samples=len(baseline_samples),
            candidate_samples=len(candidate_samples),
            worsening_pct=worsening_pct,
            interval=interval,
            budget=None,
            environment_comparability=env_status,
            verdict=nb_verdict,
            confidence=nb_confidence,
            reasons=[nb_reason],
            evaluated_at=now,
        )

    # --- 3. Threshold & CI evaluation ---
    has_warning_flag = any(
        f.severity == "warning"
        for f in (*baseline_run.reliability_flags, *candidate_run.reliability_flags)
    )

    if worsening_pct >= budget.failure_pct and interval.lower_pct > 0.0:
        verdict = Verdict.FAIL
        confidence = (
            VerdictConfidence.HIGH
            if interval.lower_pct >= budget.failure_pct and not has_warning_flag
            else VerdictConfidence.MEDIUM
        )
        reasons.append(
            f"Median worsening {worsening_pct:+.2f}% >= failure threshold "
            f"{budget.failure_pct:.2f}% "
            f"(CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%])."
        )
    elif worsening_pct >= budget.warning_pct and interval.lower_pct > 0.0:
        verdict = Verdict.WARNING
        confidence = (
            VerdictConfidence.HIGH
            if interval.lower_pct >= budget.warning_pct and not has_warning_flag
            else VerdictConfidence.MEDIUM
        )
        reasons.append(
            f"Median worsening {worsening_pct:+.2f}% >= warning threshold "
            f"{budget.warning_pct:.2f}% "
            f"(CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%])."
        )
    elif interval.lower_pct <= 0.0 and interval.upper_pct >= budget.warning_pct:
        verdict = Verdict.INCONCLUSIVE
        confidence = VerdictConfidence.LOW
        reasons.append(
            f"High variance: CI [{interval.lower_pct:+.2f}%, {interval.upper_pct:+.2f}%] "
            f"straddles 0% and warning threshold {budget.warning_pct:.2f}%."
        )
    else:
        verdict = Verdict.PASS
        confidence = (
            VerdictConfidence.HIGH
            if interval.upper_pct < budget.warning_pct and not has_warning_flag
            else VerdictConfidence.MEDIUM
        )
        reasons.append(
            f"Median change {worsening_pct:+.2f}% is within budget "
            f"(warning {budget.warning_pct:.2f}%, failure {budget.failure_pct:.2f}%)."
        )

    return RegressionResult(
        benchmark=candidate_run.definition_name,
        metric=metric,
        direction=direction,
        baseline_id=baseline_run.id,
        candidate_id=candidate_run.id,
        baseline_median=base_med,
        candidate_median=cand_med,
        baseline_samples=len(baseline_samples),
        candidate_samples=len(candidate_samples),
        worsening_pct=worsening_pct,
        interval=interval,
        budget=budget,
        environment_comparability=env_status,
        verdict=verdict,
        confidence=confidence,
        reasons=reasons,
        evaluated_at=now,
    )


def policy_exit_code(verdict: Verdict, policy: RegressionPolicy) -> ExitCode:
    """Map a regression verdict and policy to a Caliper ExitCode."""
    if verdict == Verdict.BLOCKED:
        return ExitCode.SAFETY_BLOCKED
    if verdict == Verdict.FAIL:
        if policy == RegressionPolicy.WARNING:
            return ExitCode.SUCCESS
        return ExitCode.REGRESSION_DETECTED
    if verdict == Verdict.INCONCLUSIVE:
        if policy == RegressionPolicy.STRICT:
            return ExitCode.INCONCLUSIVE
        return ExitCode.SUCCESS
    return ExitCode.SUCCESS


def aggregate_exit_code(
    results: Sequence[RegressionResult],
    policy: RegressionPolicy,
) -> ExitCode:
    """Return the highest-severity ExitCode across a list of RegressionResults."""
    if not results:
        return ExitCode.SUCCESS
    priority = [
        ExitCode.SAFETY_BLOCKED,
        ExitCode.REGRESSION_DETECTED,
        ExitCode.INCONCLUSIVE,
        ExitCode.SUCCESS,
    ]
    codes = {policy_exit_code(r.verdict, policy) for r in results}
    for code in priority:
        if code in codes:
            return code
    return ExitCode.SUCCESS


def save_regression_result(
    storage: JsonStorage,
    result: RegressionResult,
    *,
    project_id: str = "unknown",
) -> Path:
    """Persist RegressionResult under `.caliper/regressions/` and log a history event."""
    storage.ensure_layout()
    out_path = storage.root / "regressions" / f"{result.comparison_id}.json"
    storage.create_exclusive_json(out_path, result.model_dump(mode="json"))
    from caliper.storage import append_chained_event

    append_chained_event(
        storage.root / "history" / "events.jsonl",
        {
            "schema_version": "1.0",
            "id": generate_id("evt"),
            "event": "regression_comparison",
            "created_at": utc_now_iso(),
            "project_id": project_id,
            "comparison_id": result.comparison_id,
            "benchmark": result.benchmark,
            "metric": result.metric,
            "baseline_id": result.baseline_id,
            "candidate_id": result.candidate_id,
            "verdict": result.verdict.value,
        },
        record_path=out_path,
        record_rel_path=out_path.relative_to(storage.root).as_posix(),
    )
    return out_path
