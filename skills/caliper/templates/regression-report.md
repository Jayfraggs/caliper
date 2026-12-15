# Template: Regression Report

Use when a performance regression is detected (by CI, a review, a monitor, or a user report). Record facts first, then the probable cause, then the suggested fix with its tier.

```markdown
# Performance regression: <metric> in <area>

Detected: <YYYY-MM-DD> by <CI job | review | alert | report>   Severity: <vs budget or requirement>

## Summary
<One or two sentences: what regressed, by how much, since when.>

## Measurement
| Metric | Baseline | Current | Absolute change | Relative change | Spread (baseline / current) | n |
|---|---|---|---|---|---|---|
| <metric> | <value> | <value> | <value> | <percent, direction> | <x / y> | <n> |

- Benchmark and command: <exact>
- Baseline: <path, commit, date; still valid? yes | no and why>
- Environment: <same class as baseline | differences>
- Reproduced: <yes, N times | intermittent | not reproduced>
- Distinguished from noise by: <interleaved runs | deterministic counter | larger sample>
- Budget or requirement: <value and source> -> <met | exceeded>

## Attribution
- Suspect change(s): <commit range or hash; bisect result if run>
- Evidence of cause: <profile diff, counter diff, query count, allocation diff>
- Confidence: <E1 | E2 | E3 | E4>

## Probable cause
<mechanism, for example: nested loop added over user-scaled data; query moved into loop; dependency upgrade; build flag change>

## Impact
<user-visible effect, scale, affected paths, cost>

## Suggested fix
- Proposal: <change>   Tier: <GREEN | AMBER | RED>   Approval needed: <yes | no>
- Alternatives: <revert the change | narrower fix | accept with budget change (owner decision)>
- Validation plan: <benchmark and oracle>

## Status
<open | fix proposed | fix applied and verified | accepted by owner on <date>>
```

Do not hide a regression by re-baselining or loosening a gate; those are owner decisions. See [benchmarks/regression-detection](../benchmarks/regression-detection.md) and [core/continuous-monitoring](../core/continuous-monitoring.md).
