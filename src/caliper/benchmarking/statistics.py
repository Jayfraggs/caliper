"""Pure, numerically stable statistical functions (stdlib only, D-10)."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

from caliper.benchmarking.models import (
    ConfidenceInterval,
    MetricDirection,
    MetricSummary,
    PercentileValue,
)

# Two-sided 95% Student-t critical values (t_{0.975, df}) from NIST/standard t-tables.
_T_975_TABLE: dict[int, float] = {
    1: 12.7062047364,
    2: 4.3026527299,
    3: 3.1824463053,
    4: 2.7764451052,
    5: 2.5705818366,
    6: 2.4469118488,
    7: 2.3646242510,
    8: 2.3060041350,
    9: 2.2621571627,
    10: 2.2281388519,
    11: 2.2009851601,
    12: 2.1788128297,
    13: 2.1603686565,
    14: 2.1447866879,
    15: 2.1314495456,
    16: 2.1199052992,
    17: 2.1098155778,
    18: 2.1009220402,
    19: 2.0930240544,
    20: 2.0859634473,
    21: 2.0796138447,
    22: 2.0738730679,
    23: 2.0686576104,
    24: 2.0638985616,
    25: 2.0595385528,
    26: 2.0555294386,
    27: 2.0518305165,
    28: 2.0484071418,
    29: 2.0452296421,
    30: 2.0422724563,
    40: 2.0210753830,
    60: 2.0002978211,
    120: 1.9799304050,
}
_Z_975 = 1.959963984540054


def student_t_975(df: int) -> float:
    """Return the two-sided 95% Student-t quantile for *df* degrees of freedom."""
    if df < 1:
        raise ValueError("Degrees of freedom must be >= 1.")
    if df in _T_975_TABLE:
        return _T_975_TABLE[df]
    if df > 120:
        z = _Z_975
        return z + (z**3 + z) / (4.0 * df) + (5.0 * z**5 + 16.0 * z**3 + 3.0 * z) / (96.0 * df**2)
    keys = sorted(_T_975_TABLE)
    for i in range(len(keys) - 1):
        lo, hi = keys[i], keys[i + 1]
        if lo < df < hi:
            # Linear interpolation in 1/df is accurate to < 2e-4 in this range.
            w = (1.0 / df - 1.0 / lo) / (1.0 / hi - 1.0 / lo)
            return _T_975_TABLE[lo] + w * (_T_975_TABLE[hi] - _T_975_TABLE[lo])
    return _Z_975


def _validate_samples(samples: Sequence[float]) -> list[float]:
    out = [float(x) for x in samples]
    for x in out:
        if not math.isfinite(x):
            raise ValueError(f"Non-finite sample value encountered: {x!r}")
    return out


def percentile_r7(sorted_vals: Sequence[float], q: float) -> float:
    """Compute R-7 linear-interpolated percentile for q in [0, 1] on sorted values."""
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("Cannot compute percentile of empty sequence.")
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def _welford_mean_stddev(vals: Sequence[float]) -> tuple[float, float | None]:
    n = len(vals)
    if n == 0:
        raise ValueError("Empty samples")
    mean = math.fsum(vals) / n
    if n == 1:
        return mean, None
    # Two-pass compensated variance for maximum numerical stability
    sq_diffs = math.fsum((x - mean) ** 2 for x in vals)
    var = max(0.0, sq_diffs / (n - 1))
    return mean, math.sqrt(var)


def _median_sorted(sorted_vals: Sequence[float]) -> float:
    n = len(sorted_vals)
    mid = n // 2
    if n % 2 == 1:
        return sorted_vals[mid]
    return 0.5 * (sorted_vals[mid - 1] + sorted_vals[mid])


def bootstrap_median_ci(
    vals: Sequence[float],
    *,
    seed: int = 42,
    resamples: int = 2000,
) -> ConfidenceInterval:
    """Deterministic seeded percentile bootstrap 95% CI for the median."""
    n = len(vals)
    if n < 10 or n > 5000:
        raise ValueError("Bootstrap median CI requires 10 <= n <= 5000.")
    rng = random.Random(seed)
    boot_medians: list[float] = []
    for _ in range(resamples):
        draw = rng.choices(vals, k=n)
        draw.sort()
        boot_medians.append(_median_sorted(draw))
    boot_medians.sort()
    return ConfidenceInterval(
        level=0.95,
        lower=percentile_r7(boot_medians, 0.025),
        upper=percentile_r7(boot_medians, 0.975),
        method="bootstrap_percentile_0.95",
        seed=seed,
        resamples=resamples,
    )


def _detect_outliers(
    vals: Sequence[float], q25: float, q75: float, median: float, mad: float
) -> tuple[list[int], list[float], str]:
    n = len(vals)
    if n < 4:
        return [], [], "tukey_1.5_iqr"
    iqr = q75 - q25
    if iqr > 0.0:
        lo = q25 - 1.5 * iqr
        hi = q75 + 1.5 * iqr
        indices = [i for i, x in enumerate(vals) if x < lo or x > hi]
        return indices, [vals[i] for i in indices], "tukey_1.5_iqr"
    if mad > 0.0:
        indices = [i for i, x in enumerate(vals) if abs(0.6745 * (x - median) / mad) > 3.5]
        return indices, [vals[i] for i in indices], "modified_z_3.5"
    indices = [i for i, x in enumerate(vals) if x != median]
    return indices, [vals[i] for i in indices], "zero_mad_deviation"


def _average_ranks(vals: Sequence[float]) -> list[float]:
    indexed = sorted(enumerate(vals), key=lambda kv: kv[1])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i + 1
        while j < len(indexed) and indexed[j][1] == indexed[i][1]:
            j += 1
        avg_rank = 0.5 * (i + j - 1) + 1.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_rank
        i = j
    return ranks


def detect_trend_drift(samples: Sequence[float]) -> tuple[bool, float, float]:
    """Detect monotone drift across iteration order via Spearman rank correlation.

    Returns (detected, spearman_rho, t_stat).
    """
    n = len(samples)
    if n < 10:
        return False, 0.0, 0.0
    ranks_y = _average_ranks(samples)
    mean_x = 0.5 * (n + 1)
    mean_y = math.fsum(ranks_y) / n
    num = math.fsum((i + 1 - mean_x) * (ranks_y[i] - mean_y) for i in range(n))
    den_x = math.fsum((i + 1 - mean_x) ** 2 for i in range(n))
    den_y = math.fsum((ry - mean_y) ** 2 for ry in ranks_y)
    if den_x == 0.0 or den_y == 0.0:
        return False, 0.0, 0.0
    rho = max(-1.0, min(1.0, num / math.sqrt(den_x * den_y)))
    if abs(rho) >= 1.0 - 1e-12:
        t_stat = math.copysign(float("inf"), rho)
        return True, rho, t_stat
    t_stat = rho * math.sqrt((n - 2) / (1.0 - rho * rho))
    return abs(rho) >= 0.5 and abs(t_stat) >= 2.1, rho, t_stat


def detect_warmup_instability(
    samples: Sequence[float],
    warmup_samples: Sequence[float] | None = None,
) -> tuple[bool, float]:
    """Detect warmup instability by comparing early/warmup samples to steady state.

    Returns (detected, relative_shift).
    """
    if warmup_samples:
        if len(samples) < 5:
            return False, 0.0
        w_med = _median_sorted(sorted(warmup_samples))
        s_med = _median_sorted(sorted(samples))
        if s_med == 0.0:
            return False, 0.0
        rel = abs(w_med - s_med) / abs(s_med)
        return rel > 0.15, rel

    n = len(samples)
    if n < 10:
        return False, 0.0
    split = max(2, n // 5)
    early = sorted(samples[:split])
    steady = sorted(samples[split:])
    e_med = _median_sorted(early)
    s_med = _median_sorted(steady)
    if s_med == 0.0:
        return False, 0.0
    rel = abs(e_med - s_med) / abs(s_med)
    _, steady_sd = _welford_mean_stddev(steady)
    if steady_sd is not None and steady_sd > 0.0:
        return rel > 0.15 and abs(e_med - s_med) > 1.5 * steady_sd, rel
    return rel > 0.15, rel


def summarize_samples(
    name: str,
    unit: str,
    samples: Sequence[float],
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    bootstrap_seed: int = 42,
    bootstrap_resamples: int = 2000,
    deterministic: bool = False,
) -> MetricSummary:
    """Compute full descriptive stats, withheld percentiles, CIs, and outlier flags."""
    vals = _validate_samples(samples)
    n = len(vals)

    def _withheld(min_req: int) -> PercentileValue:
        return PercentileValue(
            value=None,
            status=(
                "not_applicable_deterministic"
                if deterministic
                else "insufficient_samples_for_percentile"
            ),
            min_required=min_req,
        )

    if n == 0:
        return MetricSummary(
            name=name,
            unit=unit,
            direction=direction,
            count=0,
            deterministic=deterministic,
            p90=_withheld(10),
            p95=_withheld(20),
            p99=_withheld(100),
            note="not computable: 0 samples",
        )

    sorted_vals = sorted(vals)
    mean, stddev = _welford_mean_stddev(vals)
    median = _median_sorted(sorted_vals)
    min_v = sorted_vals[0]
    max_v = sorted_vals[-1]

    if deterministic or n == 1:
        return MetricSummary(
            name=name,
            unit=unit,
            direction=direction,
            count=n,
            deterministic=deterministic,
            mean=mean,
            median=median,
            stddev=None,
            min=min_v,
            max=max_v,
            cv=None,
            mad=None,
            iqr=None,
            p90=_withheld(10),
            p95=_withheld(20),
            p99=_withheld(100),
            note=(
                "not_applicable_deterministic"
                if deterministic
                else "stddev/cv/mad/iqr not computable for n=1"
            ),
        )

    cv = (stddev / abs(mean)) if (stddev is not None and mean != 0.0) else None
    abs_devs = sorted(abs(x - median) for x in vals)
    mad = _median_sorted(abs_devs)
    q25 = percentile_r7(sorted_vals, 0.25)
    q75 = percentile_r7(sorted_vals, 0.75)
    iqr = q75 - q25

    p90 = (
        PercentileValue(value=percentile_r7(sorted_vals, 0.90), status="computed", min_required=10)
        if n >= 10
        else _withheld(10)
    )
    p95 = (
        PercentileValue(value=percentile_r7(sorted_vals, 0.95), status="computed", min_required=20)
        if n >= 20
        else _withheld(20)
    )
    p99 = (
        PercentileValue(value=percentile_r7(sorted_vals, 0.99), status="computed", min_required=100)
        if n >= 100
        else _withheld(100)
    )

    mean_ci: ConfidenceInterval | None = None
    if n >= 10 and stddev is not None:
        t_crit = student_t_975(n - 1)
        half = t_crit * (stddev / math.sqrt(n))
        mean_ci = ConfidenceInterval(
            level=0.95,
            lower=mean - half,
            upper=mean + half,
            method="student_t_0.95",
        )

    median_ci: ConfidenceInterval | None = None
    if 10 <= n <= 5000:
        median_ci = bootstrap_median_ci(vals, seed=bootstrap_seed, resamples=bootstrap_resamples)

    out_idx, out_vals, out_method = _detect_outliers(vals, q25, q75, median, mad)

    note = "stddev/cv/iqr computed; CIs require n>=10" if n < 10 else None
    if n > 5000:
        note = "bootstrap median CI withheld for n>5000"

    return MetricSummary(
        name=name,
        unit=unit,
        direction=direction,
        count=n,
        mean=mean,
        median=median,
        stddev=stddev,
        min=min_v,
        max=max_v,
        cv=cv,
        mad=mad,
        iqr=iqr,
        p90=p90,
        p95=p95,
        p99=p99,
        mean_ci=mean_ci,
        median_ci=median_ci,
        outlier_indices=out_idx,
        outlier_values=out_vals,
        outlier_method=out_method,
        note=note,
    )
