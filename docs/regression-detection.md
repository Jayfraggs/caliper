# Regression Detection & Bottleneck Analysis

Caliper evaluates performance regressions by comparing a candidate benchmark run against a baseline run using a seeded two-sample bootstrap confidence interval on the percentage worsening of the median, combined with explicit like-for-like, environment-comparability, correctness, and budget checks.

## 1. Statistical Method

1. **Worsening percentage:**
   - For `lower_is_better` metrics (e.g. `duration_ms`): $\text{worsening\%} = \frac{\text{median}_{\text{cand}} - \text{median}_{\text{base}}}{\text{median}_{\text{base}}} \times 100$.
   - For `higher_is_better` metrics (e.g. `ops_per_sec`): $\text{worsening\%} = \frac{\text{median}_{\text{base}} - \text{median}_{\text{cand}}}{\text{median}_{\text{base}}} \times 100$.
   - Positive values always mean worse performance; negative values mean improvement.
2. **Two-sample bootstrap interval:**
   - Resamples `baseline_samples` and `candidate_samples` with replacement ($2000$ iterations, default `seed=42`, `confidence_level=0.95`) using `percentile_r7` (`caliper.benchmarking.statistics.percentile_r7`).
   - Produces `[lower_pct, point_pct, upper_pct]`.

### Assumptions & Limitations

- Assumes samples within each run are independent and identically distributed.
- Does not eliminate correlated drift on shared CI runners; noisy environments widen the bootstrap interval and push ambiguous results into `INCONCLUSIVE`.
- Requires at least `min_samples` (default `20`) in both runs before issuing `PASS`, `WARNING`, or `FAIL`.

## 2. Five-Verdict Decision Table

| Verdict | Condition |
|---|---|
| `BLOCKED` | Benchmark name mismatch, non-`completed` run status, failed correctness test (`require_correctness_tests=true`), missing metric, direction mismatch, `baseline_median <= 0`, or any `blocking` reliability flag |
| `INCONCLUSIVE` | Environment comparability is `different` or `unknown` (`compare_environment=true`), sample count `< min_samples`, or budgeted high-variance CI straddles `0%` and `warning_pct` |
| `FAIL` | `worsening_pct >= failure_pct` and `interval.lower_pct > 0.0` (with budget and compatible/identical environment) |
| `WARNING` | `worsening_pct >= warning_pct` and `interval.lower_pct > 0.0` (below `failure_pct`), **or** no budget configured with `interval.lower_pct > 0.0` and `worsening_pct >= 1.0%` (D-19 cap and deadband) |
| `PASS` | Within budget (`worsening_pct < warning_pct` and CI does not straddle `0%`–`warning_pct`), or no budget configured and `interval.upper_pct < 0.0` (improvement), CI includes `0%`, or worsening is within the `1.0%` no-budget deadband |

**Key invariants:**
- Caliper **never** issues `FAIL` without a configured budget in `.caliper/budgets.yaml` (D-19: at most `WARNING` when the interval excludes zero in the worsening direction by at least `1.0%`).
- Caliper **never** issues `FAIL` when environment comparability is `different` or `unknown`.
- Every `compare` and `regression` evaluation persists a versioned record under `.caliper/regressions/<comparison_id>.json` (unless `--no-save`), appends a `regression_comparison` event to `.caliper/history/events.jsonl`, and is queryable via `caliper history regressions`.

## 3. Policies & Exit Codes

| Verdict | `warning` | `fail` | `strict` |
|---|---|---|---|
| `PASS` | `0` (`SUCCESS`) | `0` (`SUCCESS`) | `0` (`SUCCESS`) |
| `WARNING` | `0` (`SUCCESS`) | `0` (`SUCCESS`) | `0` (`SUCCESS`) |
| `INCONCLUSIVE` | `0` (`SUCCESS`) | `0` (`SUCCESS`) | `6` (`INCONCLUSIVE`) |
| `FAIL` | `0` (`SUCCESS`) | `4` (`REGRESSION_DETECTED`) | `4` (`REGRESSION_DETECTED`) |
| `BLOCKED` | `7` (`SAFETY_BLOCKED`) | `7` (`SAFETY_BLOCKED`) | `7` (`SAFETY_BLOCKED`) |

## 4. CI Usage Example

> [!WARNING]
> Shared CI runners (e.g. standard GitHub-hosted runners) experience noisy-neighbor CPU contention and variable clock speeds. Use `policy: warning` on shared runners, or run `caliper regression --policy fail` only on dedicated/self-hosted runners with pinned environments.

```yaml
- name: Evaluate performance regressions
  run: |
    caliper regression --suite core --policy warning --json > regression.json
```

By default, `caliper regression` evaluates stored runs against current baselines **without** running benchmarks; pass `--run` only when you intentionally want to execute benchmarks first.

## 5. Bottleneck Ranking (8-Factor Deterministic Score)

`caliper.analysis.rank_bottlenecks` ranks `ProfileRecord.top_functions` deterministically using 8 weighted factors (weights sum to `1.0`) and separates `observed_facts` from `hypotheses`:

1. `self_time_share` (`0.25`)
2. `cumulative_time_share` (`0.15`)
3. `allocation_pressure` (`0.15`)
4. `call_frequency` (`0.10`)
5. `io_wait_involvement` (`0.10`)
6. `benchmark_tail_ratio` (`0.10`)
7. `benchmark_variance_cv` (`0.10`)
8. `allocation_count_pressure` (`0.05`)

## 6. Injection Harness Verification

Verified in `tests/regression/test_injection_harness.py` (20 trials per synthetic scenario, `warning_pct=5.0`, `failure_pct=10.0`, `min_samples=20`):
- **0% change:** <= 5% false-positive `FAIL` rate.
- **5% slowdown:** 100% `WARNING`/`PASS` (0% `FAIL`).
- **20% slowdown:** >= 95% true-positive `FAIL` rate.
- **15% improvement:** 100% `PASS`.
- **High variance / environment `different`:** `INCONCLUSIVE` (never `FAIL`).
- **Real busy-loop timing (`@pytest.mark.slow`):** detects injected CPU busy-loop slowdown as `FAIL`.
