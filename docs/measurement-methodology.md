# Measurement Methodology and Limitations

## 1. Descriptive Statistics and Numerical Stability

- **Raw samples are authoritative:** Every summary is a pure function of raw samples and is recomputed during `caliper validate`.
- **Algorithms:** Mean and sample variance (`ddof=1`) use `math.fsum` compensated summation. Non-finite values (`NaN`, `±inf`) are rejected.
- **Small-sample behavior:**
  - `n = 0`: `count=0`, all location/spread metrics `null`.
  - `n = 1`: `mean`, `median`, `min`, `max` computed; `stddev`, `cv`, `mad`, `iqr` `null`.
  - `n < 10`: percentiles and confidence intervals withheld where required below.

## 2. Percentiles and Withholding Rules (D-10)

Percentiles use R-7 linear interpolation (`pos = p * (n - 1)`). To avoid misleading tail estimates on tiny samples, Caliper withholds percentiles below `1 / (1 - p)`:

| Percentile | Minimum Samples Required | Below Threshold |
|---|---:|---|
| `p90` | 10 | `insufficient_samples_for_percentile` (`null`) |
| `p95` | 20 | `insufficient_samples_for_percentile` (`null`) |
| `p99` | 100 | `insufficient_samples_for_percentile` (`null`) |

## 3. Confidence Intervals (95%, `n >= 10`)

- **Mean (`student_t_0.95`):** Two-sided 95% Student-t interval using NIST/standard `t_{0.975, df}` table (`df=1..30, 40, 60, 120`) with `1/df` interpolation and Cornish-Fisher asymptotic expansion for `df > 120`.
- **Median (`bootstrap_percentile_0.95`):** Deterministic seeded percentile bootstrap (`seed=42`, `resamples=2000` by default; seed and resample count recorded in summary). Withheld for `n < 10` and `n > 5000`.

### Empirical Coverage Study (`500` trials, `n=25`, `resamples=500`, `seed=2026`)

Measured on this codebase (stdlib `random.Random`):

| Distribution | Mean t-interval (95%) | Median Bootstrap (95%) | Notes |
|---|---:|---:|---|
| Normal(100, 10) | **96.2%** | **93.2%** | Near nominal 95% |
| LogNormal(mu=2, sigma=1) | **87.8%** (undercovers) | **96.4%** | t-interval undercovers on strongly skewed data |
| Heavy-tailed symmetric (slash) | — | **94.8%** | Median CI remains well-calibrated |

## 4. Outliers, Drift, and Warmup Instability

- **Outliers:** Flagged via Tukey 1.5×IQR fences (fallback: modified z-score `> 3.5` when `IQR=0` and `MAD>0`; or `x != median` when `MAD=0`). **Outliers are reported, never removed.**
- **Trend/drift:** Spearman rank correlation across iteration order (`|rho| >= 0.5` and `|t| >= 2.1`, `n >= 10`).
- **Warmup instability:** Compares `median(warmup_samples)` (or first `max(2, n // 5)` samples) against steady-state median; flags if relative shift `> 15%`.

## 5. Known Limitations

- The Student-t mean interval assumes approximate normality or moderate skewness; as shown above, it undercovers on heavily skewed latency distributions (`87.8%`). Prefer the median and its bootstrap CI for skewed latencies.
- Percentile bootstrap CIs can have slight coverage error at small `n` (`93.2%` at `n=25`).
- All intervals assume independent, identically distributed steady-state samples; autocorrelated or drifting series invalidate nominal coverage (hence the drift flag).
