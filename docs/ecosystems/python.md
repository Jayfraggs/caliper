# Python Ecosystem Guide (L1)

Tool status verified on **2026-12-21** (`Linux devbox 6.18.65 x86_64`, Python `3.12.16`).

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `cProfile` | Profiler | `cpu` | Verified | Stdlib; script-file targets |
| `tracemalloc` | Profiler | `memory`, `allocation` | Verified | Stdlib; Python allocations only |
| `py-spy` | Profiler | `cpu` | Fixture-tested, real tool NOT RUN | Requires `ptrace_scope` permissions on Linux |
| `scalene` | Profiler | `cpu`, `memory` | Fixture-tested, real tool NOT RUN | Windows memory profiling is limited; adds allocation overhead |
| `memray` | Profiler | `memory`, `allocation` | Fixture-tested, real tool NOT RUN | Linux/macOS only (Windows unsupported) |
| `pytest-benchmark` | Benchmark | microbenchmark | Implemented | Preserves raw rounds |
| `pyperf` | Benchmark | microbenchmark | Implemented | Uses calibration runs before measurement |

## Install Hints

Install optional profilers only with explicit user approval:

- `pip install scalene`
- `pip install memray` (Linux/macOS only)
- `pip install py-spy`

## Caveats

- `scalene` reports Python vs native (C) vs system CPU percentages; missing fields are warned honestly rather than fabricated.
- `memray` captures a binary `.bin` file; run `memray stats --json <capture.bin>` for machine-readable output parsed by [`MemrayAdapter`](../../src/caliper/profiling/adapters/memray_adapter.py).
- `py-spy` on Linux may be blocked by `/proc/sys/kernel/yama/ptrace_scope`; Caliper documents this and never modifies system settings.
