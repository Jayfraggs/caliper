# System-Level, Embedded, and Mobile Profiling

Use for operating-system behavior, containers, desktop and mobile applications, embedded and resource-constrained targets, and data-heavy pipelines whose cost is in data movement.

## 1. System view (Linux first)

| Question | Tool |
|---|---|
| CPU, memory, I/O, and network overview | `top`/`htop`, `vmstat`, `iostat`, `sar`, `free`, `pidstat`, container metrics |
| System calls and kernel time | `strace -c` (counts), `perf trace`, `perf top` |
| Scheduling and context switches | `pidstat -w`, `perf sched`, `perf stat -e context-switches,cpu-migrations` |
| Page faults and swapping | `vmstat`, `perf stat -e page-faults`; swapping is a red flag |
| Which process uses what | `pidstat`, `ps`, cgroup statistics |
| General diagnostic methods | Use the USE method (utilization, saturation, errors) for every resource, then drill down |

Other platforms: Instruments (macOS/iOS), Windows Performance Recorder/Analyzer and Visual Studio Profiler, PerfView (.NET).

## 2. Containers and virtualization

- Container CPU and memory limits throttle workloads; check throttling counters before blaming the code.
- Hardware counters and some profilers are unavailable in many VMs and containers; sampling still works.
- Noisy neighbors distort timing; record the environment and prefer deterministic metrics for comparison.
- Process limits (file descriptors, memory cgroups) can cause failures that look like slowness.

## 3. Mobile applications

- **Android:** Android Studio Profiler, Perfetto system traces, Jetpack Macrobenchmark and Microbenchmark for startup, scrolling jank, and frame timing. Test on representative low-end devices, release builds, and with realistic battery and thermal state.
- **iOS:** Instruments (Time Profiler, Allocations, Energy, Metal System Trace) and XCTest performance metrics, on device and in release configuration.
- Measure startup time, frame time and dropped frames, memory, battery or energy use, and network use. Emulators mislead for GPU, thermal, and energy behavior.

## 4. Embedded and resource-constrained

- Constraints are first-class requirements: code size, RAM, stack depth, flash wear, power, real-time deadlines. A "faster" change that breaks a deadline or exceeds RAM is a regression.
- Measure with hardware cycle counters or timers, logic analyzers, and vendor profilers; host-side timing is not representative.
- Check size with linker maps and `size`; check stack use with the toolchain's stack analysis; avoid dynamic allocation after init where the project forbids it.
- Optimize for the worst case and for determinism, not the average.
- Changing optimization level, compiler, or math library affects timing and size; treat as AMBER and re-verify on target hardware.

## 5. Desktop applications

Measure startup time, input-to-response latency, memory over long sessions, and responsiveness during background work. Profile with platform-native tools, keep the UI thread free of blocking work, and test with realistic data volumes and older hardware.

## 6. Data-heavy pipelines

When cost is dominated by data movement rather than computation:

- Measure bytes read, written, and shuffled, plus copies between formats; throughput in MB/s or rows/s against hardware limits.
- Check for repeated parsing, full-materialization of data that could stream, and format conversions at every stage ([patterns/data-processing](../patterns/data-processing.md)).
- Separate I/O time from CPU time; a compression or format change moves cost between them.

## 7. Safety

Do not run tracing or load on shared hosts or production without approval. Do not change kernel parameters, power governors, or system settings as part of an optimization without explicit approval (system configuration changes are AMBER or RED). For benchmarking hygiene such as fixing CPU frequency, see [benchmarks/benchmark-design](../benchmarks/benchmark-design.md).
