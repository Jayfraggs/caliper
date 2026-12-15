"""Tests for pure statistics module and empirical CI coverage study (P3)."""

from __future__ import annotations

import math
import random
import statistics

import pytest

from caliper.benchmarking import (
    bootstrap_median_ci,
    detect_trend_drift,
    detect_warmup_instability,
    percentile_r7,
    student_t_975,
    summarize_samples,
)


def test_small_n_0_1_2_handling() -> None:
    s0 = summarize_samples("d", "ms", [])
    assert s0.count == 0
    assert s0.mean is None
    assert s0.p90.status == "insufficient_samples_for_percentile"

    s1 = summarize_samples("d", "ms", [42.0])
    assert s1.count == 1
    assert s1.mean == 42.0
    assert s1.median == 42.0
    assert s1.stddev is None

    s2 = summarize_samples("d", "ms", [10.0, 20.0])
    assert s2.count == 2
    assert s2.mean == 15.0
    assert s2.median == 15.0
    assert math.isclose(s2.stddev or 0.0, statistics.stdev([10.0, 20.0]))


def test_matches_stdlib_and_nist_t_table() -> None:
    data = [10.2, 10.5, 9.8, 10.1, 10.7, 9.9, 10.4, 10.3, 10.0, 10.6, 10.2, 10.8]
    s = summarize_samples("d", "ms", data)
    assert math.isclose(s.mean or 0.0, statistics.mean(data), rel_tol=1e-12)
    assert math.isclose(s.median or 0.0, statistics.median(data), rel_tol=1e-12)
    assert math.isclose(s.stddev or 0.0, statistics.stdev(data), rel_tol=1e-12)

    # Published NIST two-sided 95% Student-t values
    assert math.isclose(student_t_975(1), 12.7062047364, rel_tol=1e-9)
    assert math.isclose(student_t_975(10), 2.2281388519, rel_tol=1e-9)
    assert math.isclose(student_t_975(25), 2.0595385528, rel_tol=1e-9)
    assert math.isclose(student_t_975(35), 2.0301079, rel_tol=5e-4)  # interpolated
    assert math.isclose(student_t_975(500), 1.964720, rel_tol=1e-4)  # asymptotic


def test_percentile_withholding_and_ci_bounds() -> None:
    s9 = summarize_samples("d", "ms", list(range(1, 10)))
    assert s9.p90.status == "insufficient_samples_for_percentile"
    assert s9.mean_ci is None
    assert s9.median_ci is None

    s10 = summarize_samples("d", "ms", list(range(1, 11)))
    assert s10.p90.status == "computed"
    assert s10.p95.status == "insufficient_samples_for_percentile"
    assert s10.mean_ci is not None
    assert s10.median_ci is not None

    s20 = summarize_samples("d", "ms", list(range(1, 21)))
    assert s20.p95.status == "computed"
    assert s20.p99.status == "insufficient_samples_for_percentile"

    s100 = summarize_samples("d", "ms", list(range(1, 101)))
    assert s100.p99.status == "computed"

    # Bootstrap median CI withheld above 5000
    s5001 = summarize_samples("d", "ms", [float(i % 10) for i in range(5001)])
    assert s5001.mean_ci is not None
    assert s5001.median_ci is None


def test_outliers_reported_never_removed_and_bootstrap_deterministic() -> None:
    vals = [10.0] * 18 + [10.1, 500.0]
    s = summarize_samples("d", "ms", vals, bootstrap_seed=123, bootstrap_resamples=500)
    assert s.count == 20
    assert 19 in s.outlier_indices
    assert 500.0 in s.outlier_values
    assert math.isclose(s.mean or 0.0, statistics.mean(vals), rel_tol=1e-12)

    ci_a = bootstrap_median_ci(vals, seed=123, resamples=500)
    ci_b = bootstrap_median_ci(vals, seed=123, resamples=500)
    assert ci_a == ci_b


def test_trend_drift_and_warmup_instability() -> None:
    drift_vals = [float(i) for i in range(20)]
    detected, rho, _ = detect_trend_drift(drift_vals)
    assert detected is True
    assert rho > 0.99

    warmup_vals = [50.0, 48.0, 45.0] + [10.0] * 17
    w_bad, shift = detect_warmup_instability(warmup_vals)
    assert w_bad is True
    assert shift > 0.15


def test_property_invariances() -> None:
    rng = random.Random(7)
    base = [rng.gauss(50.0, 5.0) for _ in range(30)]
    shuffled = list(base)
    rng.shuffle(shuffled)

    s_base = summarize_samples("d", "ms", base)
    s_shuf = summarize_samples("d", "ms", shuffled)
    assert math.isclose(s_base.mean or 0, s_shuf.mean or 0, rel_tol=1e-12)
    assert math.isclose(s_base.median or 0, s_shuf.median or 0, rel_tol=1e-12)
    assert math.isclose(s_base.stddev or 0, s_shuf.stddev or 0, rel_tol=1e-12)

    shifted = [x + 100.0 for x in base]
    s_shift = summarize_samples("d", "ms", shifted)
    assert math.isclose((s_shift.mean or 0) - 100.0, s_base.mean or 0, rel_tol=1e-12)
    assert math.isclose(s_shift.stddev or 0, s_base.stddev or 0, rel_tol=1e-12)

    scaled = [x * 3.0 for x in base]
    s_scale = summarize_samples("d", "ms", scaled)
    assert math.isclose((s_scale.mean or 0) / 3.0, s_base.mean or 0, rel_tol=1e-12)
    assert math.isclose((s_scale.stddev or 0) / 3.0, s_base.stddev or 0, rel_tol=1e-12)

    s100 = summarize_samples("d", "ms", [rng.gauss(100.0, 5.0) for _ in range(100)])
    assert (
        (s100.min or 0)
        <= (s100.p90.value or 0)
        <= (s100.p95.value or 0)
        <= (s100.p99.value or 0)
        <= (s100.max or 0)
    )
    assert percentile_r7([10.0], 0.5) == 10.0


@pytest.mark.slow
def test_ci_coverage_study() -> None:
    """Empirical 95% CI coverage across Normal, LogNormal (skewed), and Laplace (heavy-tailed)."""
    rng = random.Random(2026)
    trials = 250
    n = 25

    norm_mean_hits = 0
    norm_med_hits = 0
    skew_mean_hits = 0
    skew_med_hits = 0
    heavy_med_hits = 0

    true_lognorm_mean = math.exp(2.0 + 0.5 * 1.0)
    true_lognorm_med = math.exp(2.0)

    for i in range(trials):
        s_norm = [rng.gauss(100.0, 10.0) for _ in range(n)]
        sum_n = summarize_samples("d", "ms", s_norm, bootstrap_seed=i, bootstrap_resamples=300)
        if sum_n.mean_ci and sum_n.mean_ci.lower <= 100.0 <= sum_n.mean_ci.upper:
            norm_mean_hits += 1
        if sum_n.median_ci and sum_n.median_ci.lower <= 100.0 <= sum_n.median_ci.upper:
            norm_med_hits += 1

        s_skew = [math.exp(rng.gauss(2.0, 1.0)) for _ in range(n)]
        sum_s = summarize_samples("d", "ms", s_skew, bootstrap_seed=i, bootstrap_resamples=300)
        if sum_s.mean_ci and sum_s.mean_ci.lower <= true_lognorm_mean <= sum_s.mean_ci.upper:
            skew_mean_hits += 1
        if sum_s.median_ci and sum_s.median_ci.lower <= true_lognorm_med <= sum_s.median_ci.upper:
            skew_med_hits += 1

        # Heavy-tailed symmetric (slash-like: normal / uniform(0.1, 1))
        s_heavy = [rng.gauss(0.0, 1.0) / rng.uniform(0.1, 1.0) for _ in range(n)]
        sum_h = summarize_samples("d", "ms", s_heavy, bootstrap_seed=i, bootstrap_resamples=300)
        if sum_h.median_ci and sum_h.median_ci.lower <= 0.0 <= sum_h.median_ci.upper:
            heavy_med_hits += 1

    assert norm_mean_hits / trials >= 0.90
    assert norm_med_hits / trials >= 0.90
    assert skew_med_hits / trials >= 0.88
    assert heavy_med_hits / trials >= 0.88
    # Documented limitation: t-interval on strongly skewed LogNormal undercovers
    assert skew_mean_hits / trials < 0.96
