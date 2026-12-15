# Benchmark Adapters

Adapters are pure with respect to I/O (D-13): they never spawn processes or write files directly.

## Supported and Deferred Adapters

| Adapter | Category Support | Sampling Mapping | Warmup Control | Verification Status |
|---|---|---|---|---|
| `generic` | `custom` | `exact` (wall-clock repeats or `caliper_protocol: 1`) | Process startup included unless protocol used | **Verified** (Python 3.12) |
| `node-protocol` | `custom` | `exact` (`caliper_protocol: 1`) | Controlled via `CALIPER_WARMUP` | **Verified** (Node `v22.23.5`) |
| `pytest-benchmark` | `native` | `minimum` (`--benchmark-min-rounds=N --benchmark-max-time=0.000001`) | Internal | **Verified** (`pytest-benchmark 5.3.1`) |
| `pyperf` | `native` | `exact` (`--processes=1 --values=N`) | `--warmups=W` (run 0 calibration skipped) | **Verified** (`pyperf 2.11.0`) |
| `criterion` | `native` | `minimum` (`--sample-size >= 10`) | Time-based (not iteration-count) | **Fixture-tested, real tool NOT RUN** |
| `benchmarkjs` | `native` | `minimum` (`minSamples=N` via preload hook) | None | **Fixture-tested, real tool NOT RUN** |
| `go-test-bench` | — | — | — | Documented, not implemented (D-09) |
| `jmh` | — | — | — | Documented, not implemented (D-09) |
| `google-benchmark` | — | — | — | Documented, not implemented (D-09) |

## Extension Guide (Adding a New Adapter)

1. Subclass `BenchmarkAdapter` in `src/caliper/benchmarking/adapters/`.
2. Declare `name`, `category_support` (`native` or `custom`), `required_tools`, `sampling_honor_mode`, and `real_tool_verified = False` until exercised against the real tool.
3. Implement `detect()`, `build_invocation()`, and `parse()` without spawning processes or touching the filesystem outside parsing `output_files`.
4. Register the adapter in `AdapterRegistry` (`src/caliper/benchmarking/adapters/registry.py`) and add both fixture-output and `@pytest.mark.realtool` tests.
