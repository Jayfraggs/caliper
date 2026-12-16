# Regression Detection

Finding performance regressions early, attributing them, and avoiding both missed regressions and false alarms.

> **Toolkit vs Manual mode:** In **Toolkit mode**, `caliper compare` and `caliper regression` (`.caliper/budgets.yaml`, 5 verdicts `BLOCKED`/`INCONCLUSIVE`/`FAIL`/`WARNING`/`PASS`, policies `warning`/`fail`/`strict`) are authoritative. Manual templates (`../templates/baseline.md`, `../templates/regression-report.md`) apply in **Manual mode only**.

## 1. Detection layers

| Layer | What it catches | Notes |
|---|---|---|
| Deterministic counters in tests (allocations, queries per request, instruction counts, bundle or binary size, operation counts) | Algorithmic and structural regressions | Stable; can gate pull requests |
| Focused microbenchmarks compared to a saved baseline | Regressions in registered hot paths | Needs noise-aware comparison |
| End-to-end and load benchmarks on a schedule | Cross-component and scaling regressions | Run on stable runners; track history |
| Production monitoring (latency histograms, error rates, saturation, cost) | Regressions invisible in tests | Existing observability; alert on sustained shifts |

## 2. Baselines

- Store baselines with the commit, date, environment, command, and raw samples ([baseline](../templates/baseline.md)).
- Compare against a baseline built the same way as the candidate: same toolchain, flags, input, and machine class.
- Refresh baselines deliberately after accepted changes, toolchain upgrades, or hardware moves; never overwrite them silently to make a gate pass.

## 3. Comparing changes

1. Run base and head alternately in the same job on the same machine.
2. Compare medians with their uncertainty ([statistical-validity](statistical-validity.md)).
3. Compare against the project's budget or tolerance for that benchmark ([performance-budgets](performance-budgets.md)), not a global percentage.
4. If the result is inconclusive, collect more data or switch to a deterministic metric; do not escalate or dismiss on one sample.

## 4. Trend and change-point detection

For scheduled history, look at the series rather than single points: a gradual drift ("boiling frog") or a step change at a specific commit. Use a rolling baseline of recent runs from the same runner class and alert on a sustained shift outside the benchmark's measured variance. Statistical change-point methods exist; use the project's existing tooling or a simple documented rule.

## 5. Bisecting a regression

1. Confirm it reproduces on the suspect commit and not on the earlier one, using the same benchmark and environment.
2. Bisect the commit range with automated version control bisect, running the benchmark per step with enough repetitions to be reliable (use deterministic metrics if timing is too noisy).
3. Inspect the culprit change; profile the head to see what moved ([profiling-workflow](../core/profiling-workflow.md)).
4. Write a [regression-report](../templates/regression-report.md): metric, before/after with spread, commit, probable cause, evidence level, suggested fix and its tier.

## 6. False positives and negatives

- **False positives** erode trust: noisy runners, unpinned dependencies, shared hardware, changed inputs. Mitigate with interleaving, deterministic metrics, larger samples, and per-benchmark tolerances based on measured variance.
- **False negatives** are costly: thresholds so loose they hide drift, benchmarks that miss the real path, baselines refreshed to the new slower number. Mitigate with trend tracking and periodic review of what the benchmarks do not cover.
- Treat a flaky benchmark as a bug in the benchmark; fix or quarantine it rather than loosening everything.

## 7. What not to do

Do not impose arbitrary universal thresholds ("fail on 5% slower"). Derive tolerances from measured variance and requirements. Do not disable or loosen a gate to merge a change; discuss the regression instead. Do not hide a regression by re-baselining.

## 8. Agent behavior

When asked to check a change: locate the baseline, validate it still applies, run the targeted comparison if allowed, report using the regression template, and propose a fix at the right tier. If no baseline exists, say so, establish one on the base commit, and compare. See [continuous-monitoring](../core/continuous-monitoring.md).
