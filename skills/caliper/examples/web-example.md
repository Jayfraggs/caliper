# Example: Web Application Regression

Scenario: a pull request adds a charting feature. Afterward the page feels slower and the JavaScript bundle is larger. This is a **structure demonstration**: no browser tooling was run to produce it, so numbers are placeholders. It uses the [JavaScript/TypeScript module](../languages/javascript-typescript.md) and the regression workflow in [benchmarks/regression-detection](../benchmarks/regression-detection.md).

## 1. Trigger and classify

Trigger: the diff adds a large dependency and re-renders a list on every state change ([core/continuous-monitoring](../core/continuous-monitoring.md), level L3). Relevant metrics: bundle size (deterministic), main-thread long tasks and interaction latency, Largest Contentful Paint, layout shift.

## 2. Baseline

On the base commit, using the project's lab tooling and one fixed throttling profile:

- Production build; record the bundle size per route using the project's bundle analyzer.
- Run the synthetic audit several times; record raw scores and the median and spread.
- Record a DevTools Performance trace of the interaction in question.

Values: `<measured>` for each metric, stored under `perf/baselines/` ([baseline template](../templates/baseline.md)).

## 3. Measure the head commit the same way

Same build type, same throttling profile, same machine class, interleaved with base runs where possible. Compare bundle size first because it is deterministic; compare timing metrics with the observed noise.

## 4. Diagnose

- Bundle analyzer: identify what grew (for example the charting library loaded on every route although only one route uses it).
- Performance trace: look for long tasks and for components re-rendering on each keystroke or update; use the React Profiler to see why they rendered.
- Evidence statement: "bundle grew by `<measured>`; `<N>` re-renders per interaction versus `<N>` before; long task of `<measured>` ms" (only after measuring).

## 5. Targeted fixes (GREEN unless noted)

1. Load the charting library lazily on the route that uses it (code splitting). Confirm it does not delay the content the user needs first.
2. Stabilize props or lift state so the list does not re-render on unrelated updates; memoize only where the profiler shows cost.
3. Reserve space for the chart (explicit dimensions) so layout shift does not increase.

Replacing the charting library with a lighter one is an AMBER dependency change.

## 6. Validate

Functional tests and visual checks pass; keyboard and screen-reader behavior unchanged (accessibility is part of correctness); the chart renders identically for representative data.

## 7. Verify with the same tools

Rebuild, re-run the audit and the trace under identical conditions, and report bundle size and interaction metrics with spread. Distinguish lab results from field data; if real-user metrics exist, check them after release rather than assuming.

## 8. Guard

Add a bundle-size budget derived from measured size and the team's requirement ([benchmarks/performance-budgets](../benchmarks/performance-budgets.md)), enforced in CI as a deterministic gate; track timing metrics as trends ([core/continuous-integration](../core/continuous-integration.md)).
