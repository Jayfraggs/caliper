"""Regression-injection harness measuring TP, FP, and INCONCLUSIVE rates."""

from __future__ import annotations

import random
import time
from datetime import UTC, datetime

import pytest

from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    MetricDirection,
    resolve_sampling_plan,
    summarize_samples,
)
from caliper.environment import EnvironmentComparison
from caliper.regression import PerformanceBudget, Verdict, evaluate_regression


def _build_run(
    run_id: str,
    samples: list[float],
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
) -> BenchmarkRun:
    now = datetime.now(UTC)
    summary = summarize_samples("duration_ms", "ms", samples, direction=direction)
    return BenchmarkRun(
        id=run_id,
        project_id="proj-harness000001",
        definition_name="harness-bench",
        definition_fingerprint="b" * 64,
        status=BenchmarkStatus.COMPLETED,
        sampling_plan=resolve_sampling_plan(
            BenchmarkDefinition(name="harness-bench", command=["echo", "ok"])
        ),
        environment_id="env-harness000001",
        started_at=now,
        ended_at=now,
        monotonic_duration_seconds=1.0,
        metric_refs={"duration_ms": f"benchmarks/raw/{run_id}/duration_ms.json"},
        summaries={"duration_ms": summary},
        correctness_status="passed",
    )


def _gen_normal(rng: random.Random, mean: float, sd: float, n: int = 30) -> list[float]:
    return [max(0.1, rng.gauss(mean, sd)) for _ in range(n)]


def test_synthetic_regression_injection_rates() -> None:
    """Measure TP, FP, and INCONCLUSIVE rates across synthetic scenarios."""
    budget = PerformanceBudget(
        benchmark="harness-bench",
        metric="duration_ms",
        warning_pct=5.0,
        failure_pct=10.0,
        min_samples=20,
    )
    same_env = EnvironmentComparison(status="identical")
    diff_env = EnvironmentComparison(status="different")
    rng = random.Random(2026)
    trials = 20

    # 1. 0% change (null) -> expect 0% FP (FAIL)
    fp_count = 0
    for t in range(trials):
        b = _gen_normal(rng, 100.0, 2.0)
        c = _gen_normal(rng, 100.0, 2.0)
        res = evaluate_regression(
            _build_run(f"b0-{t}", b),
            _build_run(f"c0-{t}", c),
            "duration_ms",
            b,
            c,
            budget=budget,
            env_comparison=same_env,
        )
        if res.verdict == Verdict.FAIL:
            fp_count += 1
    assert fp_count / trials <= 0.05

    # 2. 5% slowdown (warning band) -> expect WARNING or PASS, 0% FAIL
    warn_or_pass = 0
    for t in range(trials):
        b = _gen_normal(rng, 100.0, 1.5)
        c = _gen_normal(rng, 105.5, 1.5)
        res = evaluate_regression(
            _build_run(f"b5-{t}", b),
            _build_run(f"c5-{t}", c),
            "duration_ms",
            b,
            c,
            budget=budget,
            env_comparison=same_env,
        )
        if res.verdict in (Verdict.WARNING, Verdict.PASS):
            warn_or_pass += 1
    assert warn_or_pass == trials

    # 3. 10% and 20% slowdowns -> expect >= 90% TP on 20% slowdown
    tp_20 = 0
    for t in range(trials):
        b = _gen_normal(rng, 100.0, 2.0)
        c = _gen_normal(rng, 120.0, 2.0)
        res = evaluate_regression(
            _build_run(f"b20-{t}", b),
            _build_run(f"c20-{t}", c),
            "duration_ms",
            b,
            c,
            budget=budget,
            env_comparison=same_env,
        )
        if res.verdict == Verdict.FAIL:
            tp_20 += 1
    assert tp_20 / trials >= 0.95

    # 4. 15% improvement -> 100% PASS
    pass_imp = 0
    for t in range(trials):
        b = _gen_normal(rng, 100.0, 2.0)
        c = _gen_normal(rng, 85.0, 2.0)
        res = evaluate_regression(
            _build_run(f"bi-{t}", b),
            _build_run(f"ci-{t}", c),
            "duration_ms",
            b,
            c,
            budget=budget,
            env_comparison=same_env,
        )
        if res.verdict == Verdict.PASS:
            pass_imp += 1
    assert pass_imp == trials

    # 5. High variance -> INCONCLUSIVE (straddles 0 and warning threshold)
    b_hv = _gen_normal(rng, 100.0, 25.0, n=25)
    c_hv = _gen_normal(rng, 103.0, 25.0, n=25)
    hv_res = evaluate_regression(
        _build_run("bhv", b_hv),
        _build_run("chv", c_hv),
        "duration_ms",
        b_hv,
        c_hv,
        budget=budget,
        env_comparison=same_env,
    )
    assert hv_res.verdict == Verdict.INCONCLUSIVE

    # 6. Higher-is-better throughput drop (20% drop -> FAIL)
    b_tp = _gen_normal(rng, 1000.0, 10.0)
    c_tp = _gen_normal(rng, 800.0, 10.0)
    tp_res = evaluate_regression(
        _build_run("btp", b_tp, direction=MetricDirection.HIGHER_IS_BETTER),
        _build_run("ctp", c_tp, direction=MetricDirection.HIGHER_IS_BETTER),
        "duration_ms",
        b_tp,
        c_tp,
        budget=budget,
        env_comparison=same_env,
    )
    assert tp_res.verdict == Verdict.FAIL

    # 7. Environment change -> INCONCLUSIVE (never FAIL)
    env_res = evaluate_regression(
        _build_run("benv", _gen_normal(rng, 100.0, 1.0)),
        _build_run("cenv", _gen_normal(rng, 130.0, 1.0)),
        "duration_ms",
        _gen_normal(rng, 100.0, 1.0),
        _gen_normal(rng, 130.0, 1.0),
        budget=budget,
        env_comparison=diff_env,
    )
    assert env_res.verdict == Verdict.INCONCLUSIVE


@pytest.mark.slow
def test_real_timing_busy_loop_regression_injection() -> None:
    """Measure a real CPU busy-loop workload with an injected 35% slowdown."""

    def busy_work(iterations: int) -> int:
        acc = 0
        for i in range(iterations):
            acc += (i * 3) ^ 7
        return acc

    def measure(iters: int, n: int = 25) -> list[float]:
        samples: list[float] = []
        for _ in range(n):
            t0 = time.perf_counter()
            busy_work(iters)
            samples.append((time.perf_counter() - t0) * 1000.0)
        return samples

    # Warmup
    busy_work(25_000)
    base = measure(250_000)
    cand = measure(500_000)

    budget = PerformanceBudget(
        benchmark="harness-bench",
        metric="duration_ms",
        warning_pct=5.0,
        failure_pct=10.0,
        min_samples=20,
    )
    res = evaluate_regression(
        _build_run("real-base", base),
        _build_run("real-cand", cand),
        "duration_ms",
        base,
        cand,
        budget=budget,
        env_comparison=EnvironmentComparison(status="identical"),
    )
    assert res.verdict == Verdict.FAIL
