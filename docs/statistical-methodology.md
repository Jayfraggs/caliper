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

## Extensions (V2.x)

- **Noise calibration & MDE (T1):** `caliper calibrate --machine` measures A/A pair differences and estimates the minimum detectable effect (empirical Linux devbox baseline: CV `2.29%`, A/A median `0.41%`, p95 `1.93%`, MDE `4.0%`). See [calibration.md](calibration.md).
- **Deterministic comparisons (T3):** Metrics with `deterministic: true` (such as `adapter: size`) bypass bootstrap resampling, emit `not_applicable_deterministic` for percentiles/spread, and compare directly against `%` or absolute thresholds (`warning_abs`/`failure_abs`). See [artifact-budgets.md](artifact-budgets.md).
- **Paired interleaved A/B (T4):** Randomised round ordering with paired bootstrap reduces false alarms under linear host drift (50-trial simulation, +1.5%/slot drift, σ=0.5: paired `2/50` = `4%` vs sequential unpaired `50/50` = `100%`). See [ab-measurement.md](ab-measurement.md).
- **Memory growth check (I2):** Uses Theil-Sen median slope over sampled RSS bytes and classifies conservatively (`growth_detected`, `no_sustained_growth_observed`, `inconclusive`). See [leak-check.md](leak-check.md).
