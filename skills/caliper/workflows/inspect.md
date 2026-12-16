# Workflow: Project Inspection (`caliper inspect`)

- **When to use:** First step on any unfamiliar repository, or before setting up benchmarks/profilers. See [../core/stack-detection.md](../core/stack-detection.md) for manual stack-detection principles.

## CLI Command Sequence

```bash
caliper init
caliper inspect --deep --save --json
caliper integrations --json
```

## Reading `--json` Output

- `caliper.inspect/1`: check `roots[].ecosystems`, `roots[].findings[]` (`declared_vs_observed`), `roots[].missing_tools`, and `roots[].suggestions`.
- `caliper.cli/1` (`integrations`): check `integrations[].status` (`available` vs `unavailable`, `missing_dependency`, `unsupported_platform`).

## Approvals, Exit Codes & Rules

- Read-only (`GREEN`): `caliper inspect` never executes project code.
- Exit `0`: success; exit `2`: invalid CLI args or `.caliper/config.yaml` error.
- **Never** run `caliper inspect` as proof of runtime performance.
