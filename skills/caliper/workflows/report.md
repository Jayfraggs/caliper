# Workflow: History & Reporting (`caliper history`, `caliper report`)

- **When to use:** To inspect trends, compare environments, generate evidence-linked reports, or prune expired non-authoritative artifacts. See [../benchmarks/reporting.md](../benchmarks/reporting.md).

## CLI Command Sequence

```bash
caliper history trends --benchmark <name> --metric duration_ms --json
caliper history env-diff <run_a> <run_b> --json
caliper report --kind summary --json
caliper report --kind comparison --latest --json
caliper history prune --json   # dry-run by default
```

## Reading `--json` Output

- `caliper.history/1`: check `disclaimer` (`"historical records are evidence, not universal truths"`), `points[]`, and `sparkline`.
- `caliper.report/1`: check `report.report_id`, `report.evidence_links[]`, and `files`.

## Approvals, Exit Codes & Rules

- `caliper history prune --apply` requires `SafetyPolicy` approval (exit `7` if non-interactive without token); baselines, experiments, and history are never prunable.
- **Never** omit reliability flags or caveats from a report.
