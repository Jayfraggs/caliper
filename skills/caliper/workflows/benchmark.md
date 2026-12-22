# Workflow: Benchmarking & Baselines (`caliper benchmark`, `caliper baseline`)

- **When to use:** To establish reproducible measurements and immutable baselines. See [../benchmarks/benchmark-design.md](../benchmarks/benchmark-design.md) and [../benchmarks/statistical-validity.md](../benchmarks/statistical-validity.md).

## CLI Command Sequence

```bash
caliper benchmark new --name <name> --command <argv...>
caliper benchmark validate --name <name> --json
caliper benchmark --name <name> --warmup 5 --iterations 30 --save-baseline --json
caliper benchmark ab --name <name> --baseline-ref main --candidate-ref WORKTREE --rounds 5 --json
caliper benchmark leakcheck --duration 5 --json -- <cmd...>
caliper calibrate --machine --json
caliper budget suggest --benchmark <name>
caliper baseline show <name> --json
```

## Reading `--json` Output

- `caliper.benchmark/1`: check `results[].run.status`, `results[].run.summaries.<metric>` (`median`, `median_ci`, `p95`, `cv`, `deterministic`), `results[].run.reliability_flags`, and `results[].saved_baseline_id`.

## Approvals, Exit Codes & Rules

- Benchmarking is `GREEN` locally (`RED` for production targets and unapproved external load-test hosts).
- Exit `3`: execution failure; exit `5`: correctness failure; exit `6`: `insufficient_samples`; exit `7`: safety blocked; exit `8`: adapter unavailable; exit `9`: run lock held.
- **Never** overwrite a baseline silently (`caliper baseline create --replace` only after explicit acceptance).
