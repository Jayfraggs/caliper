# Workflow: Regression Detection (`caliper compare`, `caliper regression`)

- **When to use:** To compare a candidate run against a baseline or evaluate a suite against `.caliper/budgets.yaml`. See [../benchmarks/regression-detection.md](../benchmarks/regression-detection.md).

## CLI Command Sequence

```bash
caliper compare --baseline <base_or_run_id> --candidate <run_id> --policy fail --json
caliper regression --suite <suite> --policy warning --json
```

## Reading `--json` Output

- `caliper.regression/1`: check `exit_code` and `results[]` (`verdict`, `worsening_pct`, `interval.lower_pct`/`upper_pct`, `environment_comparability`, `confidence`, `reasons`).

## Approvals, Exit Codes & Rules

- `caliper regression` **never** runs benchmarks unless `--run` is passed.
- Exit `0`: `PASS`/`WARNING` (or `FAIL` under `warning` policy); exit `4`: `FAIL` under `fail`/`strict`; exit `6`: `INCONCLUSIVE` under `strict`; exit `7`: `BLOCKED`.
- **Never** report `INCONCLUSIVE` as `PASS` or `FAIL` without a budget.
