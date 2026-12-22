# Workflow: Profiling (`caliper profile`)

- **When to use:** To find where CPU time, memory, or allocations go on a representative workload. See [../core/profiling-workflow.md](../core/profiling-workflow.md) for method guidance.

## CLI Command Sequence

```bash
caliper profile --list-tools --json
caliper profile --target <path_or_cmd> --mode cpu --for-run <run-id> --json
caliper profile diff <prof-a> <prof-b> --json
caliper profile --baseline-run <run-a> --candidate-run <run-b> --json
```

## Reading `--json` Output

- `caliper.profile/1`: check `profile.status`, `profile.parse_status`, `profile.overhead_disclosure`, `profile.original_output` (preserved byte-for-byte), `profile.top_functions`, `profile.allocation_hotspots`, and `analysis` (`observed`, `inference`, `hypothesis`, `recommendation`).

## Approvals, Exit Codes & Rules

- Profiling is `GREEN` for local targets (`RED` if targeting production).
- Exit `0`: completed; exit `3`: execution failed/timed out; exit `7`: safety blocked; exit `8`: profiler unavailable.
- **Never** compare instrumented profile timings directly against uninstrumented benchmark timings.
