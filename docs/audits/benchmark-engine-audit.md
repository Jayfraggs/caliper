# Benchmark Engine Audit (P4)

**Date:** 2026-12-15  
**Environment:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`, Python `3.12.16`

## Real-Tool Verification vs Fixture-Only

| Adapter | Status | Evidence |
|---|---|---|
| `generic` | **Verified (real run)** | Executed real Python subprocesses (`time.sleep(0.005)`) |
| `node-protocol` | **Verified (real run)** | Executed `node v22.23.5` with `performance.now()` + `caliper_protocol: 1` |
| `pytest-benchmark` | **Verified (real run)** | Executed `pytest-benchmark 5.3.1` (`--benchmark-min-rounds`, `--benchmark-json`) |
| `pyperf` | **Verified (real run)** | Executed `pyperf 2.11.0` (`--processes=1 --values=N --warmups=W --output`) |
| `criterion` | **Fixture-tested, real tool NOT RUN** | `cargo 1.100.0` is installed, but no live Criterion crate was compiled/run (offline crate fetch not attempted) |
| `benchmarkjs` | **Fixture-tested, real tool NOT RUN** | `node v22.23.5` is installed, but `npm install benchmark` was not run |

## Known Weaknesses and Observed Noise Sources

- Shared cloud VM (`2` vCPUs) exhibits scheduling jitter on short (`< 5 ms`) sleep-based benchmarks.
- `generic` wall-clock repetition includes Python/process startup overhead per iteration unless the workload emits `caliper_protocol: 1`.
- Windows (`msvcrt`, `taskkill /T /F`, `NODE_OPTIONS` quoting on real Windows) and macOS remain unverified.
