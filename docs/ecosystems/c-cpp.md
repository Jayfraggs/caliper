# C and C++ Ecosystem Guide (L3)

Tool versions observed on **2026-12-21** (`Linux devbox 6.18.65 x86_64`): `gcc 13.3.0`, `g++`, `clang`, `clang++`, `cmake`, `valgrind`.

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `google-benchmark` | Benchmark | microbenchmark | Fixture-tested, real tool NOT RUN | Separates `iteration` samples from `aggregate` entries |
| `perf` | Profiler | `cpu` | Existing adapter (Linux) | Requires `perf_event_paranoid` permissions & debug symbols |
| `valgrind` (callgrind) | Profiler | `cpu` | Fixture-tested, real tool NOT RUN | 20×+ instrumentation overhead; NOT comparable to timing benchmarks |
| macOS (`sample`/`xctrace`) & Windows (`ETW`/VS) | Profiler | — | Documented only | Not implemented as adapters |

## Caveats

- Always build benchmarks with `-DCMAKE_BUILD_TYPE=Release` (argv array, never shell strings). [`GoogleBenchmarkAdapter`](../../src/caliper/benchmarking/adapters/google_benchmark_adapter.py) flags `library_build_type=debug` as a **blocking** warning and `cpu_scaling_enabled=true` as a noise warning.
- Valgrind callgrind measures instruction fetches (`Ir`) under heavy instrumentation; never compare callgrind timings to Release benchmark runs.
