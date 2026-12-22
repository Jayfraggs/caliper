"""Memory growth ('leak') estimator and POSIX RSS sampler (I2, D-40/D-41).

Honest vocabulary: `growth_detected`, `no_sustained_growth_observed`, `inconclusive`.
A finite observation can never prove the absence of a leak ("no leak").
"""

from __future__ import annotations

import os
import random
import statistics
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

LeakStatus = Literal["growth_detected", "no_sustained_growth_observed", "inconclusive"]

_SPARK_BLOCKS = "▁▂▃▄▅▆▇█"


def sample_pid_rss_bytes(pid: int) -> int | None:
    """Read current RSS in bytes for `pid` from Linux `/proc/<pid>/statm` (no psutil)."""
    statm = Path(f"/proc/{pid}/statm")
    if not statm.is_file():
        return None
    try:
        parts = statm.read_text(encoding="utf-8").split()
        if len(parts) < 2:
            return None
        resident_pages = int(parts[1])
        page_size = os.sysconf("SC_PAGE_SIZE")
        return resident_pages * int(page_size)
    except (OSError, ValueError):
        return None


def theil_sen_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute robust Theil-Sen median pairwise slope."""
    n = len(xs)
    if n < 2 or n != len(ys):
        return 0.0
    slopes: list[float] = []
    for i in range(n):
        xi, yi = xs[i], ys[i]
        for j in range(i + 1, n):
            dx = xs[j] - xi
            if dx != 0.0:
                slopes.append((ys[j] - yi) / dx)
    return float(statistics.median(slopes)) if slopes else 0.0


def _rolling_min(vals: Sequence[float], window: int = 3) -> list[float]:
    if window <= 1:
        return list(vals)
    return [min(vals[max(0, i - window + 1) : i + 1]) for i in range(len(vals))]


def render_sparkline(values: Sequence[int | float]) -> str:
    """Render a compact Unicode sparkline for human-readable reports."""
    if not values:
        return ""
    lo = min(values)
    hi = max(values)
    span = hi - lo
    if span <= 0:
        return _SPARK_BLOCKS[0] * len(values)
    out: list[str] = []
    for v in values:
        idx = int(((v - lo) / span) * (len(_SPARK_BLOCKS) - 1))
        out.append(_SPARK_BLOCKS[max(0, min(len(_SPARK_BLOCKS) - 1, idx))])
    return "".join(out)


def analyze_memory_series(
    timestamps_s: Sequence[float],
    rss_bytes: Sequence[int],
    *,
    warmup_fraction: float = 0.2,
    min_growth_bytes_per_sec: float = 1024.0,
    bootstrap_iterations: int = 300,
    seed: int = 42,
    min_post_warmup_samples: int = 6,
) -> dict[str, Any]:
    """Analyze a memory time series after discarding warm-up.

    Returns one of: `growth_detected`, `no_sustained_growth_observed`, `inconclusive`.
    """
    if len(timestamps_s) != len(rss_bytes):
        raise ValueError("timestamps_s and rss_bytes must have the same length.")

    n_total = len(timestamps_s)
    warmup_end = int(n_total * max(0.0, min(0.8, warmup_fraction)))
    ts = [float(t) for t in timestamps_s[warmup_end:]]
    ys = [float(y) for y in rss_bytes[warmup_end:]]

    if len(ts) < min_post_warmup_samples or (ts[-1] - ts[0]) <= 0.0:
        return {
            "status": "inconclusive",
            "reason": (
                f"Insufficient post-warmup samples ({len(ts)} < {min_post_warmup_samples}) "
                "or zero observation span."
            ),
            "post_warmup_samples": len(ts),
            "slope_bytes_per_sec": None,
            "slope_ci_lower": None,
            "slope_ci_upper": None,
            "total_growth_bytes": 0,
            "monotonicity": None,
            "plateau_detected": False,
            "sparkline": render_sparkline(rss_bytes),
            "caveat": (
                "RSS includes allocator caching and fragmentation; a finite run can "
                "never prove the absence of a leak."
            ),
        }

    slope = theil_sen_slope(ts, ys)
    rng = random.Random(seed)
    n = len(ts)
    boot_slopes: list[float] = []
    for _ in range(bootstrap_iterations):
        idxs = sorted(rng.choices(range(n), k=n))
        bs_ts = [ts[i] for i in idxs]
        bs_ys = [ys[i] for i in idxs]
        if bs_ts[-1] > bs_ts[0]:
            boot_slopes.append(theil_sen_slope(bs_ts, bs_ys))

    boot_slopes.sort()
    if boot_slopes:
        lo_idx = max(0, int(0.025 * (len(boot_slopes) - 1)))
        hi_idx = min(len(boot_slopes) - 1, int(0.975 * (len(boot_slopes) - 1)))
        ci_lo = boot_slopes[lo_idx]
        ci_hi = boot_slopes[hi_idx]
    else:
        ci_lo = slope
        ci_hi = slope

    smoothed = _rolling_min(ys, window=3)
    steps = len(smoothed) - 1
    pos_steps = sum(1 for i in range(steps) if smoothed[i + 1] > smoothed[i])
    non_neg_steps = sum(1 for i in range(steps) if smoothed[i + 1] >= smoothed[i])
    monotonicity = (pos_steps / steps) if steps > 0 else 0.0
    sustained_ratio = (non_neg_steps / steps) if steps > 0 else 0.0

    # Plateau check: compare second half slope to first half slope.
    mid = n // 2
    first_slope = theil_sen_slope(ts[:mid], ys[:mid]) if mid >= 2 else slope
    second_slope = theil_sen_slope(ts[mid:], ys[mid:]) if (n - mid) >= 2 else slope
    plateau = first_slope > min_growth_bytes_per_sec and second_slope <= max(
        min_growth_bytes_per_sec * 0.5, 0.2 * first_slope
    )

    total_growth = int(ys[-1] - ys[0])
    status: LeakStatus
    if (
        ci_lo > min_growth_bytes_per_sec
        and not plateau
        and monotonicity >= 0.4
        and sustained_ratio >= 0.7
    ):
        status = "growth_detected"
        reason = (
            f"Sustained RSS growth observed: slope {slope:.1f} B/s "
            f"(95% CI [{ci_lo:.1f}, {ci_hi:.1f}] B/s > {min_growth_bytes_per_sec:.1f} B/s)."
        )
    else:
        status = "no_sustained_growth_observed"
        if plateau:
            reason = "Initial rise plateaued in the second half of the post-warmup window."
        else:
            reason = (
                f"No sustained growth above {min_growth_bytes_per_sec:.1f} B/s observed "
                f"(slope {slope:.1f} B/s, 95% CI [{ci_lo:.1f}, {ci_hi:.1f}] B/s)."
            )

    return {
        "status": status,
        "reason": reason,
        "post_warmup_samples": n,
        "slope_bytes_per_sec": round(slope, 2),
        "slope_ci_lower": round(ci_lo, 2),
        "slope_ci_upper": round(ci_hi, 2),
        "total_growth_bytes": total_growth,
        "monotonicity": round(monotonicity, 4),
        "plateau_detected": plateau,
        "sparkline": render_sparkline(rss_bytes),
        "caveat": (
            "RSS includes allocator caching and fragmentation; a finite run can "
            "never prove the absence of a leak."
        ),
    }
