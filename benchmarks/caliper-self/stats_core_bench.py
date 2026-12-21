"""Self-benchmark for Caliper's statistics and regression engine hot paths (G5)."""

from __future__ import annotations

import json
import random

from caliper.benchmarking.models import MetricDirection
from caliper.benchmarking.statistics import percentile_r7, summarize_samples
from caliper.regression.engine import bootstrap_worsening_interval


def main() -> None:
    rng = random.Random(1337)
    baseline = [10.0 + rng.gauss(0.0, 0.5) for _ in range(200)]
    candidate = [10.8 + rng.gauss(0.0, 0.5) for _ in range(200)]
    sorted_base = sorted(baseline)

    p95 = percentile_r7(sorted_base, 0.95)
    summary = summarize_samples(
        "fixed",
        "ms",
        baseline,
        direction=MetricDirection.LOWER_IS_BETTER,
        bootstrap_seed=42,
        bootstrap_resamples=1000,
    )
    interval = bootstrap_worsening_interval(
        baseline,
        candidate,
        MetricDirection.LOWER_IS_BETTER,
        confidence_level=0.95,
        iterations=1000,
        seed=42,
    )
    # Emit a deterministic compact marker so stdout isn't empty.
    print(
        json.dumps(
            {
                "p95": round(p95, 4),
                "median": round(summary.median or 0.0, 4),
                "ci_lower": round(interval.lower_pct, 4),
                "ci_upper": round(interval.upper_pct, 4),
            }
        )
    )


if __name__ == "__main__":
    main()
