# Benchmark Definitions and Sampling Plans

Benchmark definitions live at `.caliper/benchmarks/definitions/<name>.yaml` (see [templates/benchmark.yaml](../templates/benchmark.yaml)).

## Fields

- `name`: ASCII-only identifier (`^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`); non-ASCII or leading-dash names are rejected with exit code `2`
- `category`: one of `microbenchmark`, `function`, `component`, `end_to_end`, `startup`, `memory`, `throughput`, `latency`, `io`, `gpu`, `load`, `artifact`
- `adapter`: `generic`, `pytest-benchmark`, `pyperf`, `criterion`, `benchmarkjs`, `node-protocol`, `go-test-bench`, `jmh`, `benchmarkdotnet`, `google-benchmark`, `autocannon`, `k6`, `locust`, `size`
- `command`: `argv` list (never a shell string)
- `correctness_command`: optional `argv` list run before measurement
- `metrics`: list of `{name, unit, direction, deterministic}` (`lower_is_better` or `higher_is_better`)
- `process_metrics`: optional opt-in POSIX `os.wait4` metrics (`peak_rss_bytes`, `cpu_user_seconds`, `cpu_system_seconds`, `cpu_utilisation`, `voluntary_ctx_switches`, `involuntary_ctx_switches`, `io_read_bytes`, `io_write_bytes`)
- `artifacts`: optional list of `{name, path, measure}` entries for `adapter: size`
- `load`: optional `LoadTestSpec` (`url`, `duration_seconds`, `virtual_users`, `request_rate`, `server_command`) for HTTP load adapters
- `inputs`: declared input files with `sha256` fingerprints for workload provenance

Each definition produces a deterministic `canonical_fingerprint()` (SHA-256) recorded in every run and baseline.

## Sampling Plan Provenance

`warmup_iterations`, `measurement_iterations`, and `minimum_samples` resolve in order:

1. `cli` override
2. `definition` override
3. `config` (`.caliper/config.yaml` `benchmarking.*`)
4. `default` (`5` / `30` / `20`)

Every run records both the resolved values and the source (`cli`, `definition`, `config`, or `default`).
