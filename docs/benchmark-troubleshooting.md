# Benchmark Troubleshooting

## Exit code `8` (`TOOL_UNAVAILABLE`)

The definition's adapter reported a missing tool or dependency (e.g. `pytest-benchmark` or `pyperf` not installed in the active Python environment). Run `caliper benchmark adapters` to inspect availability.

## Exit code `9` (`RUN_LOCK_HELD`)

Another `caliper benchmark` process holds `.caliper/cache/run.lock`. Wait for it to finish; if the previous process crashed, `FileLock` cleans up stale locks automatically once the PID is no longer alive.

## Exit code `5` (`VALIDATION_OR_CORRECTNESS_FAILURE`)

The definition's `correctness_command` exited non-zero before measurement started. Fix the correctness failure before re-running.

## Exit code `6` (`INCONCLUSIVE` / `insufficient_samples`)

Fewer than `minimum_samples` completed. Increase `--iterations` or check `--timeout`.
