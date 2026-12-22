# Benchmark Adapters

Adapters are pure with respect to I/O (D-13): they never spawn processes or write files directly.

## Supported and Deferred Adapters

| Adapter | Category Support | Sampling Mapping | Warmup Control | Verification Status |
|---|---|---|---|---|
| `generic` | `custom` | `exact` (wall-clock repeats or `caliper_protocol: 1`) | Process startup included unless protocol used | **Verified** (Python 3.12) |
| `node-protocol` | `custom` | `exact` (`caliper_protocol: 1`) | Controlled via `CALIPER_WARMUP` | **Verified** (Node `v22.23.5`) |
| `size` | `artifact` | `deterministic` (double measurement check) | Not applicable | **Verified** (built-in) |
| `pytest-benchmark` | `native` | `minimum` (`--benchmark-min-rounds=N --benchmark-max-time=0.000001`) | Internal | **Verified** (`pytest-benchmark 5.3.1`, live re-run) |
| `pyperf` | `native` | `exact` (`--processes=1 --values=N`) | `--warmups=W` (run 0 calibration skipped) | **Verified** (`pyperf 2.11.0`, live re-run) |
| `criterion` | `native` | `minimum` (`--sample-size >= 10`) | Time-based (not iteration-count) | **Verified** (`criterion 0.5.1`, live run) |
| `benchmarkjs` | `native` | `minimum` (`minSamples=N` via preload hook) | None | **Fixture-tested, real tool NOT RUN** |
| `go-test-bench` | `native` | `exact` (`-count=N -json`) | Go benchmark loop | **Verified** (`go1.24.3`, live run) |
| `jmh` | `native` | `exact` (`-wi W -i I -rf json`) | JVM forks + warmup iterations | **Verified** (`JMH 1.37` / OpenJDK 21, live run) |
| `benchmarkdotnet` | `native` | `exact` (`--warmupCount W --iterationCount I`) | Workload/Actual only | **Verified** (`BenchmarkDotNet 0.15.8` / .NET 10, live run) |
| `google-benchmark` | `native` | `exact` (`--benchmark_repetitions=N`) | `--benchmark_min_warmup_time` | **Verified** (`libbenchmark 1.8.3`, live run) |
| `autocannon` | `load` | `aggregate_percentiles` | `warmup_seconds` | **Fixture-tested, real tool NOT RUN** |
| `k6` | `load` | `aggregate_percentiles` | `warmup_seconds` | **Fixture-tested, real tool NOT RUN** |
| `locust` | `load` | `aggregate_percentiles` | `warmup_seconds` | **Fixture-tested, real tool NOT RUN** |

## Extension Guide (Adding a New Adapter)

1. Subclass `BenchmarkAdapter` in `src/caliper/benchmarking/adapters/`.
2. Declare `name`, `category_support` (`native` or `custom`), `required_tools`, `sampling_honor_mode`, and `real_tool_verified = False` until exercised against the real tool.
3. Implement `detect()`, `build_invocation()`, and `parse()` without spawning processes or touching the filesystem outside parsing `output_files`.
4. Register the adapter in `AdapterRegistry` (`src/caliper/benchmarking/adapters/registry.py`) and add both fixture-output and `@pytest.mark.realtool` tests.
