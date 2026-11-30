# Reporting

How to communicate performance results so they are honest, reproducible, and decision-ready.

## 1. Principles

- Lead with the verdict and the numbers; put method after.
- Report **absolute and relative** change together, with the direction that is better.
- Show spread and sample size next to every central value.
- State the evidence level ([operating-principles](../core/operating-principles.md)) and what is **not** proven.
- Separate measured facts from estimates and from recommendations.
- Never imply a tool ran if it did not; list commands actually executed.
- Include failures and inconclusive results; they are results.

## 2. Table format

| Metric | Before | After | Change | Spread (before / after) | n |
|---|---|---|---|---|---|
| Execution time (median) | 120 ms | 84 ms | 30% faster | 4 ms / 3 ms | 30 |
| Peak memory | 450 MB | 320 MB | 28.9% lower | 5 MB / 4 MB | 10 |
| Throughput | 500 ops/s | 650 ops/s | 30% higher | 12 / 15 | 20 |

These values only illustrate the format. Real reports contain only measured values.

Relative change is `(after - before) / before`. For metrics where lower is better, describe it as "lower" or "faster"; for higher-is-better metrics, "higher". Avoid ambiguous phrases like "2x better".

## 3. What every report includes

1. **Question and target:** what was optimized and the requirement or budget.
2. **Method:** benchmark command, input, environment (hardware, OS, runtime, build flags), warm-up, number of runs, interleaving.
3. **Results table** as above, plus raw-data location.
4. **Verdict:** improved, regressed, unchanged within noise, or inconclusive, with the reasoning.
5. **Correctness evidence:** tests run, oracle used, tolerance policy.
6. **Trade-offs:** memory, tail latency, startup, complexity.
7. **Tier decisions and approvals** ([risk-classification](../core/risk-classification.md)).
8. **Limitations and unproven items.**
9. **Next steps** and guards added.

Use [performance-report](../templates/performance-report.md) for optimization work, [regression-report](../templates/regression-report.md) for detected regressions, [benchmark-results](../templates/benchmark-results.md) for raw comparisons, and [baseline](../templates/baseline.md) for reference points.

## 4. Charts

Use charts only when they clarify: distributions (box plots, histograms) for latency; time series for trends and soak tests; flame graphs for profiles. Label axes with units, show the sample size, and keep the same scale across before and after.

## 5. Tone and honesty

- "Median latency improved 30% (120 ms to 84 ms), outside the observed noise of 4 ms" is a claim. "It is much faster now" is not.
- If the effect is within noise, write "inconclusive: the difference (2 ms) is smaller than the run-to-run spread (4 ms)".
- If you could not measure, write "not measured" and explain what would be needed.
- Do not generalize beyond the tested workload and environment.

## 6. Short form (for chat or pull request comments)

```
Result: <improved|regressed|inconclusive> - <metric> <before> -> <after> (<relative change>), n=<runs>, spread <x>.
Correctness: <tests/oracle>.
Tier: <GREEN|AMBER|RED> <approval if any>.
Not proven: <list>.
Raw data: <location>.
```
