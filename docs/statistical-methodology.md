# Statistical Methodology

Canonical summary of Caliper's comparison and regression statistics. For single-run sampling statistics (R-7 quantiles, percentile withholding, t-interval, outlier flagging), see [measurement-methodology.md](measurement-methodology.md).

## Comparison Method

- **Worsening percentage:** positive values always indicate worse performance relative to baseline (direction-aware for `lower_is_better` and `higher_is_better`).
- **Bootstrap confidence interval:** seeded two-sample percentile bootstrap (`2000` iterations, default `seed=42`, `confidence_level=0.95`) using `caliper.benchmarking.statistics.percentile_r7`.
- **Sample floor:** requires `min_samples` (default `20`) per side before issuing `PASS`, `WARNING`, or `FAIL`.

## Assumptions & Limits

- Assumes samples within each run are i.i.d.; shared CI runners can violate this with noisy-neighbor drift.
- Small sample counts or high variance widen the bootstrap interval; budgeted comparisons straddling `0%` and `warning_pct` become `INCONCLUSIVE`.
- Injection harness results live in `tests/regression/test_injection_harness.py` and are summarized in [regression-detection.md](regression-detection.md#6-injection-harness-verification).
