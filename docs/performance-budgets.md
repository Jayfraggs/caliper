# Performance Budgets

Budgets live in `.caliper/budgets.yaml` (template: `templates/performance-budget.yaml`) and are resolved with precedence: exact `(benchmark, metric)` → `(benchmark, *)` → `(*, metric)` → `(*, *)`.

## Schema

```yaml
version: "1.0"
performance_budgets:
  - benchmark: example-microbenchmark
    metric: duration_ms
    direction: lower_is_better
    warning_pct: 5.0
    failure_pct: 10.0
    min_samples: 20
```

Aliases `warning_threshold_percent`, `failure_threshold_percent`, and `minimum_samples` are also accepted. Validation enforces `warning_pct <= failure_pct`. For deterministic metrics (such as `adapter: size`), optional absolute thresholds `warning_abs` and `failure_abs` are evaluated directly via `evaluate_deterministic_comparison` without bootstrap sampling (see [artifact-budgets.md](artifact-budgets.md)).

To generate a valid starting-point budget file from measured A/A host noise, run `caliper calibrate --machine` followed by `caliper budget suggest --benchmark <name>` (see [calibration.md](calibration.md)).

## Missing-Budget Policy (D-19 / FX1 T3)

When no budget matches a benchmark/metric (with sufficient samples and compatible environment):
- Worsening with CI excluding `0%` and `worsening_pct >= 1.0%` → **`WARNING`** (never `FAIL`).
- Worsening with CI excluding `0%` but `worsening_pct < 1.0%` → **`PASS`** (within the `1.0%` no-budget deadband).
- Improvement with CI excluding `0%` → **`PASS`**.
- CI including `0%` → **`PASS`** (`"no statistically supported change was found"`).

See [regression-detection.md](regression-detection.md) for the full 5-verdict table and [ci-integration.md](ci-integration.md) for policy-to-exit-code mapping.
