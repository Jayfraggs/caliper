# Profiler Integrations

Capability matrix for all profiler adapters registered in `src/caliper/profiling/adapters/registry.py`. Use `caliper profile --capabilities --json` for live detection on the current machine.

| Adapter | Ecosystem | Platforms | Modes | Permissions | Status |
| --- | --- | --- | --- | --- | --- |
| `cprofile` | Python | Linux, macOS, Windows | `cpu` | Standard user | **Verified** (`stdlib`) |
| `tracemalloc` | Python | Linux, macOS, Windows | `memory`, `allocation` | Standard user | **Verified** (`stdlib`) |
| `generic` | Any | Linux, macOS, Windows | `cpu` | Standard user | **Verified** (built-in) |
| `node-cpuprof` | Node.js | Linux, macOS, Windows | `cpu` | Standard user | **Verified** (`node v22.23.5`) |
| `node-heap-prof` | Node.js | Linux, macOS, Windows | `memory`, `allocation` | Standard user | **Verified** (`node v22.23.5`) |
| `scalene` | Python | Linux, macOS, Windows | `cpu`, `memory` | Standard user | **Verified** (`scalene 2.4.0`, live run; CLI updated to `scalene run`) |
| `memray` | Python | Linux, macOS | `memory`, `allocation` | Standard user | **Verified** (`memray 1.21.0`, live run; `top_allocations_by_size` + post-step fixed) |
| `py-spy` | Python | Linux, macOS, Windows | `cpu` | May require `ptrace`/admin | **Verified** (`py-spy 0.4.4`, live run; uses shared Speedscope parser) |
| `jfr` | Java | Linux, macOS, Windows | `cpu`, `memory`, `allocation` | Standard user (JDK 11+) | **Verified** (`openjdk 21`, live run; post-step + total shares wired) |
| `dotnet-trace` | C# / .NET | Linux, macOS, Windows | `cpu` | Standard user | **Verified** (`dotnet-trace 11.0.756701`, live run; `.nettrace` output path fixed) |
| `go-pprof` | Go | Linux, macOS, Windows | `cpu`, `memory`, `allocation` | Standard user | **Verified** (`go1.24.3`, live run; post-step + memory units wired) |
| `valgrind` | C/C++ | Linux, macOS | `cpu` | Standard user | **Verified** (`valgrind-3.22.0`, live run; compressed `fn=(id)` symbol fix) |
| `perf` | Native / Linux | Linux | `cpu` | `perf_event_paranoid` / root | Fixture-tested; real tool NOT RUN in this VM |
| `cargo-flamegraph` | Rust | Linux, macOS | `cpu` | Same as `perf`/DTrace | Fixture-tested; real tool NOT RUN in CI |
| `samply` | Native / Cross | Linux, macOS, Windows | `cpu` | OS profiler permissions | Fixture-tested; real tool NOT RUN in CI |
| `nsight` | GPU (CUDA) | Linux, Windows | — | — | Documented only (not implemented) |

See [profiling.md](profiling.md) for usage and [profile-interpretation.md](profile-interpretation.md) for reading results.
