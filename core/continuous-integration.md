# Continuous Integration for Performance

CI is where "continuous" becomes real. This module describes patterns, not a single required setup. Prefer the CI system and benchmark tools the project already uses.

## 1. Choose metrics that survive noisy runners

Shared CI machines are noisy. Rank metrics by how stable they are there:

| Metric | Stability on shared CI | Use |
|---|---|---|
| Instruction counts, allocation counts, query counts, bundle size, binary size, memory high-water mark | High (deterministic or nearly) | **PR gates** |
| Algorithmic step counters or operation counts exposed by the code | High | PR gates |
| Wall-clock time, throughput, tail latency | Low to medium | Trend tracking; gate only with noise-aware comparison on dedicated or controlled runners |

Gate pull requests on deterministic metrics where possible and track timing as a trend.

## 2. Three layers

1. **Per pull request (fast).** Focused benchmarks for registered hot paths, deterministic counters, bundle-size and query-count checks. Run base and head **in the same job**, alternating, to cancel machine drift.
2. **Scheduled (thorough).** Nightly or weekly runs of the full benchmark suite on a stable runner, with results stored as history for trend and change-point detection ([regression-detection](../benchmarks/regression-detection.md)).
3. **Pre-release (expensive).** Load or soak tests in a production-like staging environment. These are costly: ask before adding them ([risk-classification](risk-classification.md)). Never target production without RED approval.

## 3. Practices

- Pin the toolchain, dependency versions, input datasets, and build flags used for benchmarks.
- Record environment metadata with every result (CPU model, core count, OS, runtime version, commit).
- Store raw results as CI artifacts, not just summaries.
- Report to the pull request: a table of base versus head with spread, and a clear verdict (improved, unchanged within noise, regressed).
- Make gates configurable from the project's budget file, with thresholds derived from measured variance ([performance-budgets](../benchmarks/performance-budgets.md)).
- Fail closed for deterministic metrics; warn for noisy ones until their noise floor is known.
- Keep benchmark jobs separate from correctness jobs so a flaky timing result never hides a test failure.

## 4. Illustrative workflow skeleton

This is a generic sketch, not a drop-in. Action versions and runner labels change; check your CI provider's documentation and replace the placeholder commands with the project's own.

```yaml
name: perf-check
on:
  pull_request:
    paths: ["src/**", "bench/**"]   # adjust to your layout
jobs:
  bench:
    runs-on: ubuntu-latest          # use a stable or dedicated runner for timing gates
    steps:
      - uses: actions/checkout@v4   # use the current supported major version
        with: { fetch-depth: 0 }
      - name: Build base and head
        run: ./scripts/build-both.sh "${{ github.base_ref }}" "${{ github.sha }}"   # project-specific
      - name: Run benchmarks, alternating base and head
        run: ./scripts/bench-compare.sh   # project-specific; writes raw results
      - name: Upload raw results
        uses: actions/upload-artifact@v4
        with: { name: bench-raw, path: bench-out/ }
      - name: Compare with noise-aware rules
        run: ./scripts/bench-verdict.sh   # reads budgets; exits non-zero only on deterministic regressions
```

## 5. Scheduled checks and alerts

- Schedule the full suite; compare the latest results with a rolling baseline of recent runs on the same runner class.
- Alert on a sustained shift, not on one noisy sample.
- When an alert fires, return to step 1 of the loop: establish a fresh baseline before proposing a fix.

## 6. Production signals

Use existing observability (OpenTelemetry traces and metrics, Prometheus histograms, Grafana dashboards, APM) to confirm that CI wins matter in real use. Alert on SLO burn and on movement in the user-facing metric. Treat production profiling as RED unless the project already runs continuous profiling and the owner approves.

## 7. What the agent does about CI

- Detects existing perf jobs and follows them ([stack-detection](stack-detection.md)).
- Proposes (AMBER if it adds infrastructure or cost) a minimal job when none exists.
- Never edits CI to disable or loosen a perf gate to make a change pass.
