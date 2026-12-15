# Continuous Monitoring

Performance work is not a one-off audit. This module defines when to pay attention to a change and how much attention is proportionate. It does not authorize rewriting working code.

## 1. How continuity actually happens

An agent skill cannot run in the background. Continuity comes from combining:

1. **Skill activation** on relevant requests and diffs (the `description` in [SKILL.md](../SKILL.md)).
2. **Project instructions** that tell the agent to apply this skill when certain paths change ([adapters/portable-agents](../adapters/portable-agents.md)).
3. **Optional agent hooks**, where the agent supports them ([adapters](../adapters/portable-agents.md)).
4. **CI jobs** that benchmark and gate changes ([continuous-integration](continuous-integration.md)).
5. **Existing monitoring and observability** in production.

## 2. Hot-path registry

Keep `perf/hotpaths.md` (or the project's equivalent) listing performance-sensitive code and why it is sensitive:

```
- path/or/symbol           reason (profile, SLO, complexity)       benchmark / budget
- src/parser/tokenize.py   40% of request CPU in profile (date)    bench/test_tokenize.py
```

Add an entry when a profile or requirement shows that a region matters. Remove entries that stop mattering. A path is "performance-sensitive" if it is in the registry, has an associated benchmark or budget, appears in a recent profile, sits in a loop over user-scaled data, or is on a request path with a latency requirement.

## 3. Triggers

Engage when a change does any of the following:

| Trigger in the diff | Why it matters |
|---|---|
| Edits a function in the hot-path registry or one with an existing benchmark | Established baseline can regress |
| Adds a loop over unbounded or user-scaled data, especially nested loops or `in list` / linear search inside a loop | Accidental quadratic behavior |
| Adds a query, API call, file read, or RPC inside a loop or per request item | N+1 and round-trip cost |
| Changes serialization, parsing, regexes, or string building in a data path | Throughput and allocation |
| Adds or changes allocation patterns: large temporary objects, copies, growing collections | Memory pressure and GC |
| Changes locking, threading, async, or queue structure | Contention, scaling, deadlock risk |
| Changes caching, pagination, batching, or retry/timeout settings | Latency and correctness |
| Bumps a dependency, runtime, compiler, or build/optimization flag | Silent global effects |
| Adds frontend dependencies, large assets, or render-path changes | Bundle size, rendering, web vitals |
| Changes a query, index, ORM relation, or schema | Plans and round trips |
| Changes model, batch size, precision, or device placement | GPU/latency/throughput |

## 4. Proportionate response

Choose the lightest level that fits. Escalate only if the lighter level shows a concern.

| Level | Action | When |
|---|---|---|
| L0 | Nothing | Cold code, no trigger |
| L1 | One-line note in the review | Minor trigger, low stakes |
| L2 | Static review against [review-checklist](review-checklist.md) and the relevant pattern module | Trigger present, no benchmark available |
| L3 | Targeted benchmark of the changed function versus the recorded baseline, with noise-aware comparison | Registered hot path, or L2 raised a concern |
| L4 | Profile and full optimization loop | L3 shows a regression, or a budget is at risk |

## 5. Compare against the baseline

1. Locate the baseline ([baseline](../templates/baseline.md), `perf/baselines/`, saved benchmark history, CI history).
2. Check that it is still valid: same benchmark, input, build type, toolchain, and comparable hardware. If hardware, runtime, compiler, or dependencies changed, re-baseline on the base commit first.
3. Run old and new under equivalent conditions (alternate runs where possible).
4. Compare using the project's budget ([performance-budgets](../benchmarks/performance-budgets.md)) and the noise floor ([statistical-validity](../benchmarks/statistical-validity.md)). Do not apply a fixed universal percentage.
5. Report using [regression-report](../templates/regression-report.md) if a regression is found.

## 6. When to intervene versus leave alone

Intervene when there is evidence (measurement or a clear complexity problem) **and** the change is within your tier **and** the benefit is worth the churn. Leave code alone when it is cold, meets its budget, or the gain is within noise. A regression found in someone else's change gets a report and a suggested fix, not a silent rewrite. If the fix is AMBER or RED, ask.

## 7. Keep the registry and baselines honest

- Refresh a baseline after intentional changes, toolchain upgrades, or hardware moves.
- Note the date, commit, environment, and command in every baseline.
- Do not delete history; append to the [ledger](../templates/performance-ledger.md).
