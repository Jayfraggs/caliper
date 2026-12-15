# Template: Performance Report

The closing report for an optimization engagement. Keep it short enough to read on a phone; link to raw data. Fill every section, using "not done" or "not measured" where applicable.

```markdown
# Performance report: <topic>

Date: <YYYY-MM-DD>   Commit(s): <hashes>   Author: <person or agent>

## Outcome (one paragraph)
<Verdict first: improved | regressed | unchanged within noise | inconclusive | proposal only. State the headline number with unit and direction.>

## Results
| Metric | Before | After | Change (absolute and relative) | Spread | n |
|---|---|---|---|---|---|
| <metric> | <value> | <value> | <value, percent, direction> | <value> | <n> |

Evidence level: <E1 | E2 | E3 | E4>. Kind of benchmark: <micro | component | end-to-end>.

## What was done
1. <Step, with the tool or command actually run>
2. <...>

## Findings
- <Bottleneck, share of resource, evidence artifact>

## Changes made
| Change | Tier | Approval | Kept / reverted / inconclusive | Reason |
|---|---|---|---|---|
| <change> | <GREEN | AMBER | RED> | <n/a | who and when> | <status> | <one line> |

## Correctness evidence
- Tests run: <command, result>
- Oracle: <golden | differential | tolerance>
- Concurrency checks: <race detector or stress runs | not applicable>

## Trade-offs
<memory, tail latency, startup, complexity, portability>

## Not proven / limitations
- <what was not measured, environments not covered, tools unavailable>

## Guards and next steps
- Guard added or recommended: <benchmark | budget | CI check | alert>
- Pending approvals: <proposal and tier>
- Next candidates: <ranked list>

## Artifacts
<profiles, raw benchmark data, ledger entry, baseline file>
```

Reporting principles: [benchmarks/reporting](../benchmarks/reporting.md).
