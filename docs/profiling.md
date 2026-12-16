# Profiling (`caliper profile`)

> **Important:** Profile timings are instrumented and are **not** comparable to benchmark timings. Profile records (`prof-*`) are stored separately in `.caliper/profiles/` and are rejected by `benchmark compare`.

## Supported Profilers

| Tool | Modes | Platforms | Permissions | Verification Status |
|---|---|---|---|---|
| `cprofile` | `cpu` | Linux, macOS, Windows | Standard user | **Verified** (Python 3.12 stdlib) |
| `tracemalloc` | `memory`, `allocation` | Linux, macOS, Windows | Standard user | **Verified** (Python 3.12 stdlib) |
| `node-cpuprof` | `cpu` | Linux, macOS, Windows | Standard user | **Verified** (Node `v22.23.5`) |
| `py-spy` | `cpu` | Linux, macOS, Windows | `ptrace` / `CAP_SYS_PTRACE` / root | **Fixture-tested, real tool NOT RUN** |
| `perf` | `cpu` | Linux only | `perf_event_paranoid <= 1` or `CAP_PERFMON` | **Fixture-tested, real tool NOT RUN** |
| `cargo-flamegraph` | `cpu` | Linux, macOS | `perf` / DTrace | **Documented, real tool NOT RUN** |
| `samply` | `cpu` | Linux, macOS, Windows | Standard / OS sampler | **Documented, real tool NOT RUN** |
| `generic` | all | Linux, macOS, Windows | Depends on tool | **Verified** (opaque preservation) |
| `jfr`, `go-pprof`, `valgrind`, `nsight` | — | — | — | Documented, not implemented |

## Usage

- Explicit command: `caliper profile --tool cprofile -- python3 script.py`
- Benchmark definition: `caliper profile --benchmark my-bench --tool tracemalloc --mode allocation`
- Directory scope (safe plan, no execution): `caliper profile --target src/`
- List tools: `caliper profile --list-tools`

## Raw Output Preservation

`profiling.preserve_original_output` is fixed to `true` in config schema `1.2`. Original `.prof`, `.cpuprofile`, and snapshot files are copied byte-for-byte into `.caliper/profiles/raw/<profile_id>/` with SHA-256 hashes recorded.
