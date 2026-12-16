# Performance Budgets

A budget is a stated limit on a metric, tied to a requirement and to measured variability. This skill does **not** impose universal thresholds (such as "fail on 5% slower"): the right number depends on the project, the metric, and the noise.

> **Toolkit vs Manual mode:** In **Toolkit mode**, `.caliper/budgets.yaml` (validated by `caliper regression` / `caliper compare`) is the single source of truth. `perf/budgets.md` applies in **Manual mode only**.

## 1. Start from requirements

Sources of a budget, strongest first:

1. A written requirement or service-level objective (for example a latency percentile at a given load).
2. A user-experience target (frame time, page-load metric, response to input).
3. A resource or cost constraint (memory limit, binary size, battery, cloud cost per operation).
4. The current measured performance, used as a "do not get worse" guard when no requirement exists.

If there is no requirement, ask the user, or propose a budget derived from item 4 and label it provisional.

## 2. Derive the tolerance from measurement

A regression gate must exceed the benchmark's noise or it will produce false alarms.

1. Run the benchmark repeatedly on the base commit under the CI or reference environment (many runs, several days if the environment drifts).
2. Compute the central value and the spread across runs (not within-run spread only).
3. Set the tolerance above the observed run-to-run spread, with a margin justified by that data, and record how it was chosen in `perf/budgets.md`.
4. Re-derive after changes to hardware, runtime, toolchain, or the benchmark itself.
5. Prefer deterministic metrics for hard gates; use timing for trends and warnings until its noise floor is known.

## 3. Types of budget

| Type | Example metric | Gate suggestion |
|---|---|---|
| Absolute limit | p99 latency at stated load, peak memory, bundle size, startup time | Hard fail on deterministic metrics; warn or fail on timing based on measured margin |
| Relative to baseline | Change versus last accepted baseline | Noise-aware comparison with the tolerance above |
| Trend | Slow drift over weeks | Alert on sustained shift in the history ([regression-detection](regression-detection.md)) |
| Efficiency | CPU-seconds or cost per request | Track against capacity and cost goals |

External published guidelines (for example web performance "good" definitions) can inform a user-facing budget; treat them as a source, check the current official definition, and still measure your own variability.

## 4. Where budgets live

Keep `perf/budgets.md` (or the project's equivalent) with, for each budget: metric, limit, benchmark and command, environment, how derived, date, owner, and how it is enforced (CI job, alert). Link to the baseline.

```
- metric: p99 latency, GET /search at 200 rps
  limit: <set from requirement>
  measured baseline: <median and spread, N runs, date, commit>
  tolerance basis: <how the margin was chosen from observed variance>
  enforced by: <job or alert name>
```

## 5. Using budgets

- Check changes against the budget at the right level ([continuous-monitoring](../core/continuous-monitoring.md)).
- When a budget is exceeded: confirm it is real (rerun, deterministic metric), find the cause, report with the [regression template](../templates/regression-report.md), and fix or escalate. Do not raise the budget to make a change pass without the owner's decision.
- When a budget is comfortably met, stop optimizing that path; the work is done.
- Budgets are living documents: review them when requirements or infrastructure change.

## 6. Agent behavior

Ask for the requirement when missing; propose a measured, provisional budget clearly labeled; never present an invented number as a standard; never loosen a budget silently. Changing a budget or a gate is the owner's decision: propose it.
