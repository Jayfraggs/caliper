# C# / .NET Ecosystem Guide (L2)

Tool versions observed on **2026-12-21** (`Linux devbox 6.18.65 x86_64`): `dotnet 10.0.115`.

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `benchmarkdotnet` | Benchmark | microbenchmark | Fixture-tested, real tool NOT RUN | Requires `-c Release`; only `Workload/Actual` entries used |
| `dotnet-trace` | Profiler | `cpu` | Fixture-tested, real tool NOT RUN | Speedscope JSON via shared [`speedscope.py`](../../src/caliper/profiling/adapters/speedscope.py) |

## BenchmarkDotNet Notes

- Run with `dotnet run -c Release -- --exporters json --artifacts <dir> --warmupCount <w> --iterationCount <i>`.
- **No Debug builds:** BenchmarkDotNet refuses unoptimised assemblies; [`BenchmarkDotNetAdapter`](../../src/caliper/benchmarking/adapters/benchmarkdotnet_adapter.py) surfaces this as an actionable error.
- **Raw samples:** Only `IterationMode == "Workload"` and `IterationStage == "Actual"` entries are used as samples (`Pilot`, `Warmup`, and `Overhead` are excluded).
- **Memory metrics:** Add `[MemoryDiagnoser]` to import `allocation_bytes_per_op` and `gen0collections`/`gen1collections`/`gen2collections`.

## dotnet-trace Notes

- Install globally (user approval required): `dotnet tool install --global dotnet-trace`.
- Collect Speedscope JSON: `dotnet-trace collect --format speedscope --output trace.speedscope.json -- <app>`.
