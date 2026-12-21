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

Aliases `warning_threshold_percent`, `failure_threshold_percent`, and `minimum_samples` are also accepted. Validation enforces `warning_pct <= failure_pct`.

## Missing-Budget Policy (D-19 / FX1 T3)

When no budget matches a benchmark/metric (with sufficient samples and compatible environment):
- Worsening with CI excluding `0%` → **`WARNING`** (never `FAIL`).
- Improvement with CI excluding `0%` → **`PASS`**.
- CI including `0%` → **`PASS`** (`"no statistically supported change was found"`).

See [regression-detection.md](regression-detection.md) for the full 5-verdict table and [ci-integration.md](ci-integration.md) for policy-to-exit-code mapping.
