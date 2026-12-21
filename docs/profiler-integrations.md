# Profiler Integrations

Capability matrix for all profiler adapters registered in `src/caliper/profiling/adapters/registry.py`. Use `caliper profile --capabilities --json` for live detection on the current machine.

| Adapter | Ecosystem | Platforms | Modes | Permissions | Status |
| --- | --- | --- | --- | --- | --- |
| `cprofile` | Python | Linux, macOS, Windows | `cpu` | Standard user | Built-in (`stdlib`), live-tested |
| `tracemalloc` | Python | Linux, macOS, Windows | `memory`, `allocation` | Standard user | Built-in (`stdlib`), live-tested |
| `generic` | Any | Linux, macOS, Windows | `cpu` | Standard user | Built-in, live-tested |
| `node-cpuprof` | Node.js | Linux, macOS, Windows | `cpu` | Standard user | Fixture-tested (requires `node`) |
| `py-spy` | Python | Linux, macOS, Windows | `cpu` | May require `ptrace`/admin | Fixture-tested; real tool NOT RUN in CI |
| `perf` | Native / Linux | Linux | `cpu` | `perf_event_paranoid` / root | Fixture-tested; real tool NOT RUN in CI |
| `cargo-flamegraph` | Rust | Linux, macOS | `cpu` | Same as `perf`/DTrace | Documented / real tool NOT RUN in CI |
| `samply` | Native / Cross | Linux, macOS, Windows | `cpu` | OS profiler permissions | Documented / real tool NOT RUN in CI |
| `jfr` | Java | Cross-platform | — | — | Documented only (not implemented) |
| `go-pprof` | Go | Cross-platform | — | — | Documented only (not implemented) |
| `valgrind` | C/C++ | Linux | — | — | Documented only (not implemented) |
| `nsight` | GPU (CUDA) | Linux, Windows | — | — | Documented only (not implemented) |

See [profiling.md](profiling.md) for usage and [profile-interpretation.md](profile-interpretation.md) for reading results.
