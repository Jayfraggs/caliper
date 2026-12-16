# Workflow: Guided Optimisation (`caliper optimise`)

- **When to use:** Whenever making a performance change. See [../core/optimization-workflow.md](../core/optimization-workflow.md) and [../core/risk-classification.md](../core/risk-classification.md).

## CLI Command Sequence

```bash
caliper optimise start --benchmark <name> --title "<title>" --file <path> --json
caliper optimise baseline <exp_id> --json
caliper optimise hypothesis <exp_id> --hypothesis "<what & expected delta>" --change-type local-algorithm --json
caliper optimise propose <exp_id> --json
# If AMBER/RED: stop and ask user, then: caliper optimise approve <exp_id> --interactive --json
# Agent edits code here
caliper optimise record-change <exp_id> --file <path> --json
caliper optimise check <exp_id> --json
caliper optimise candidate <exp_id> --json
caliper optimise compare <exp_id> --json
caliper optimise decide <exp_id> --decision keep --reason "<rationale>" --json
```

## Reading `--json` Output

- `caliper.optimise/1`: check `experiment.state`, `experiment.tier`, `experiment.performance_verdict`, `experiment.escalation_flags`, and `legal_next_states`.

## Approvals, Exit Codes & Rules

- Exit `5`: illegal transition, missing correctness, or invalid `keep` gate; exit `7`: `AMBER`/`RED` approval required, fingerprint mismatch, or missing recovery plan without Git.
- **Never** claim an optimisation succeeded without `decision: keep` and `state: recorded`. Caliper never auto-reverts code.
