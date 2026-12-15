# Template: Benchmark Results

A raw before/after comparison from a benchmark run. Use together with the [baseline](baseline.md) (the "before" side).

```markdown
# Benchmark results: <benchmark name>

- Date: <YYYY-MM-DD>
- Base commit (before): <hash>    Candidate (after): <hash or change description>
- Command (identical for both): <exact command>
- Environment: <same as baseline | list differences>
- Method: warm-up <n>, measured runs <n> per side, independent processes <n>, order <alternating | sequential>

## Summary
| Metric | Before | After | Absolute change | Relative change | Spread before / after | n | Verdict |
|---|---|---|---|---|---|---|---|
| <metric> | <median + unit> | <median + unit> | <value + unit> | <percent, direction> | <x / y> | <n> | <improved | regressed | inconclusive> |

## Verdict reasoning
<why the verdict follows from the numbers: difference versus noise, interval if computed, practical significance>

## Raw data
- Before: <path>
- After: <path>

## Correctness check run alongside
- Tests: <command and result>
- Oracle: <golden | differential | tolerance policy>
- Output equivalence: <how checked>

## Caveats
<limitations: microbenchmark vs end-to-end, cold/warm, unusual runs, excluded samples and the rule used>
```

## Guidance

- Compute relative change as `(after - before) / before` and say which direction is better.
- If the difference is within noise, the verdict is **inconclusive**; do not write "improved".
- Report excluded samples and the pre-stated rule that excluded them.
- See [benchmarks/statistical-validity](../benchmarks/statistical-validity.md) and [benchmarks/reporting](../benchmarks/reporting.md).
