# Benchmark Definitions and Sampling Plans

Benchmark definitions live at `.caliper/benchmarks/definitions/<name>.yaml` (see [templates/benchmark.yaml](../templates/benchmark.yaml)).

## Fields

- `name`: identifier (`[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}`)
- `category`: one of `microbenchmark`, `function`, `component`, `end_to_end`, `startup`, `memory`, `throughput`, `latency`, `io`, `gpu`
- `adapter`: `generic`, `pytest-benchmark`, `pyperf`, `criterion`, `benchmarkjs`, `node-protocol`
- `command`: `argv` list (never a shell string)
- `correctness_command`: optional `argv` list run before measurement
- `metrics`: list of `{name, unit, direction}` (`lower_is_better` or `higher_is_better`)
- `inputs`: declared input files with `sha256` fingerprints for workload provenance

Each definition produces a deterministic `canonical_fingerprint()` (SHA-256) recorded in every run and baseline.

## Sampling Plan Provenance

`warmup_iterations`, `measurement_iterations`, and `minimum_samples` resolve in order:

1. `cli` override
2. `definition` override
3. `config` (`.caliper/config.yaml` `benchmarking.*`)
4. `default` (`5` / `30` / `20`)

Every run records both the resolved values and the source (`cli`, `definition`, `config`, or `default`).
