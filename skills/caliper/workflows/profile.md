# Workflow: Profiling (`caliper profile`)

- **When to use:** To find where CPU time, memory, or allocations go on a representative workload. See [../core/profiling-workflow.md](../core/profiling-workflow.md) for method guidance.

## CLI Command Sequence

```bash
caliper profile --list-tools --json
caliper profile --target <path_or_cmd> --mode cpu --json
```

## Reading `--json` Output

- `caliper.profile/1`: check `profile.status`, `profile.parse_status`, `profile.overhead_disclosure`, `profile.original_output` (preserved byte-for-byte), `profile.top_functions`, and `profile.allocation_hotspots`.

## Approvals, Exit Codes & Rules

- Profiling is `GREEN` for local targets (`RED` if targeting production).
- Exit `0`: completed; exit `3`: execution failed/timed out; exit `7`: safety blocked; exit `8`: profiler unavailable.
- **Never** compare instrumented profile timings directly against uninstrumented benchmark timings.
