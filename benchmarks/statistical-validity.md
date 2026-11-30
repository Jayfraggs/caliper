# Statistical Validity

How to decide whether a before/after difference is real. Keep this practical: the goal is honest verdicts, not statistical ceremony.

## 1. Know your noise

Run the **same** code several times and look at the spread. That spread is the noise floor of this benchmark on this machine. Sources: CPU frequency scaling and turbo, thermal throttling, noisy neighbors, background tasks, OS scheduling, cache state, memory layout and address randomization, JIT compilation, garbage collection, network jitter, and disk state.

## 2. Summaries

| Statistic | Use |
|---|---|
| **Median** | Default central value; robust to outliers |
| **Mean** | When total work matters or the distribution is symmetric; sensitive to outliers |
| **Min** | An estimate of the best case with the least interference; useful for deterministic compute microbenchmarks, but never the only number reported |
| **Spread**: interquartile range, median absolute deviation, standard deviation | Show variability next to the central value |
| **Percentiles (p50, p95, p99, max)** | For latency: tail behavior matters; compute from raw samples or properly merged histograms, never by averaging percentiles |

Report the sample count, the central value, the spread, and which statistic you used.

## 3. Outliers

Do not silently delete data. Decide the rule *before* looking (for example, "report all runs; flag samples beyond a documented robust bound") and keep raw samples. A consistent bimodal pattern is information (two regimes: cold/warm, two code paths, CPU migration), not noise to remove.

## 4. Deciding whether a difference is real

1. Collect enough interleaved samples of old and new (more samples when variance is high).
2. Compute the difference in medians (or means) and its uncertainty. Use a confidence interval from a bootstrap or the harness's own estimate (Criterion.rs, benchstat, BenchmarkDotNet, JMH, and pyperf all report spread or significance). For non-normal timing distributions, rank-based tests (for example Mann-Whitney) are more appropriate than a t-test; benchstat applies such a test.
3. Decide:
   - Interval clearly excludes zero **and** the effect is large enough to matter: **improved** (or **regressed**).
   - Interval includes zero or the change is smaller than the noise floor: **inconclusive**.
4. Statistical significance is not practical significance: a statistically real 0.5% gain may not be worth added complexity. Compare to the requirement and the maintenance cost.
5. Beware of looking at many metrics or many benchmarks and reporting only the ones that moved: with enough comparisons some will differ by chance. State what you planned to compare.

## 5. Inconclusive results (required handling)

If the change is within noise, do **not** claim success. Instead:

1. Report the result as **inconclusive** with the numbers.
2. Investigate the measurement quality: more iterations, longer runs, interleaving, a larger or more representative input, process isolation, fixed frequency, fewer background tasks.
3. Try a more stable metric: instruction counts, allocation counts, or operation counters, which are far less noisy than wall time.
4. If still inconclusive, **revert**, because it has not paid for its complexity ([operating-principles](../core/operating-principles.md)), and record it in the ledger.

## 6. Special effects

- **Warm-up and JIT:** the first iterations are slower and may include compilation; discard them (and report them separately if startup matters). Check that steady state is truly reached: plot samples over time.
- **Cold versus warm cache:** keep the regime the same for both sides.
- **Garbage collection:** a single GC pause can dominate a short run; use enough iterations to include GC in proportion, and report allocation alongside time.
- **Frequency scaling and thermal drift:** long runs heat the machine; interleaving and shorter randomized order help.
- **Hardware variation across machines:** compare only runs from the same machine class; do not mix CI runners of different types.
- **Autocorrelation:** consecutive samples can be correlated (cache or thermal state). Independent processes and interleaving reduce this.
- **Coordinated omission** in load tests can understate tail latency: see [load-testing](load-testing.md).

## 7. Reporting numbers

Always give absolute and relative change together. Compute relative change as `(after - before) / before`. Say which direction is better. Examples of phrasing: "median latency 120 ms to 84 ms (30% lower), spread 4 ms and 3 ms, 30 interleaved runs"; "peak memory 450 MB to 320 MB (28.9% lower)"; "throughput 500 to 650 ops/s (30% higher)". These are illustrative formats, not expectations.

## 8. Quick decision table

| Observation | Verdict |
|---|---|
| Improvement much larger than spread, consistent across interleaved runs | Improved |
| Improvement similar in size to spread | Inconclusive |
| Improves in one order and not the other | Measurement artifact; inconclusive |
| Faster median but worse p99 | Mixed; report both, decide against the requirement |
| Faster but memory or startup got worse | Trade-off; report; AMBER if substantial |
