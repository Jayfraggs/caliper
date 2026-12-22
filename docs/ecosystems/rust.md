# Rust Ecosystem Guide (L4)

Tool versions observed on **2026-12-21** (`Linux devbox 6.18.65 x86_64`): `rustc 1.100.0`, `cargo 1.100.0`.

## Tool Matrix

| Tool | Kind | Status | Notes |
|---|---|---|---|
| `criterion` | Benchmark | Fixture-tested, real tool NOT RUN | Fresh `CRITERION_HOME` per run; parses `**/new/sample.json` |
| `cargo-flamegraph` | Profiler | Fixture-tested, real tool NOT RUN | Preserves SVG; structured stacks require folded stacks/`perf` |
| `samply` | Profiler | Fixture-tested, real tool NOT RUN | Parses Firefox Profiler JSON (`.json` / `.json.gz`) |
| `divan` | Benchmark | Documented, not implemented | No verified stable machine-readable JSON output |
| nightly `#[bench]` | Benchmark | Documented, not implemented | Unstable nightly harness; no stable JSON contract |
| `dhat` / `heaptrack` | Memory | Documented recipe only | Enable `dhat` crate feature flag manually when needed |

## Build-Profile Awareness

[`inspect_rust_build_profile`](../../src/caliper/detection/rust_profile.py) reads `Cargo.toml` and `rust-toolchain(.toml)` statically (never edits files):

- Running benchmarks on `dev` or `opt-level = 0` emits `blocking_flags: ["unoptimised_profile"]`.
- Profiling `release`/`bench` without debug symbols (`debug = false` / `0` / `"none"`) warns and recommends `debug = true` or `debug = "line-tables-only"`.
- Captures `opt-level`, `lto`, `codegen-units`, `panic`, `toolchain`, `[[bench]]` (`harness = false`), and workspace members.

## Platform Notes

- `cargo-flamegraph` wraps `perf` on Linux (governed by `perf_event_paranoid`) and `dtrace` on macOS.
- `samply` supports Linux, macOS, and Windows; Caliper never changes system performance settings.
