# CPU Profiling

Use when time is dominated by computation: high CPU use, slow compute-bound work, or poor throughput per core. Covers hotspot identification, instruction and cache behavior, and telling CPU-bound from I/O-bound.

## 1. CPU-bound or not?

Compare wall time with CPU time (`time` reports user+sys versus real). Low CPU versus wall means waiting, so go to [io-network](io-network.md) or [concurrency](concurrency.md). Near-full CPU on one core means a single-thread hotspot; many busy cores with poor scaling means contention.

## 2. Choose the tool by need

| Question | Tool and why |
|---|---|
| Which functions use the time? | A **sampling profiler** for the runtime: Linux `perf record`, `py-spy`, `cProfile`, Go `pprof`, JFR or async-profiler for the JVM, `node --cpu-prof`, `dotnet-trace`, Instruments (macOS/iOS), Visual Studio Profiler (Windows). Sampling has low overhead and shows real distribution. |
| Where inside a function? | Line-level view: `perf annotate`, `line_profiler` (Python), Scalene, IDE profilers. Use after you know the function. |
| Why is the CPU slow (stalls)? | Hardware counters via `perf stat` (cycles, instructions, branch-misses, cache-misses) or Intel VTune. IPC far below what the hardware can do points to memory stalls or mispredictions. |
| Is data contention or false sharing involved? | `perf c2c` on Linux x86; see [concurrency](concurrency.md). |
| How is it shaped? | Flame graph from stack samples (FlameGraph scripts, `cargo flamegraph`, speedscope, built-in viewers). Width equals share of samples. |
| Where do system calls go? | `strace -c`/`perf trace` (Linux). Many small syscalls usually mean missing buffering or batching. |

Prefer what the project already uses. If nothing exists, start with the stdlib or runtime-native profiler.

## 3. Procedure

1. Pin down a reproducible, representative workload ([benchmark-design](../benchmarks/benchmark-design.md)).
2. Build in release mode with symbols or line tables. Native code: keep frame pointers or use DWARF unwinding so stacks resolve.
3. Collect a sampling profile of the steady state. Save the artifact and the command.
4. Read it top-down: self time first, then cumulative. Note surprising frames (allocation, locking, logging, serialization, regex, reflection).
5. For the top candidate, get line-level detail or counters to learn *why* it is slow: algorithmic (too much work), memory-bound (cache misses), branchy (mispredictions), or call-overhead-bound.
6. Hand off to the fix: [algorithmic-complexity](../patterns/algorithmic-complexity.md) first, then [data-structures](../patterns/data-structures.md), then lower-level tuning.

## 4. Reading hardware counters

| Signal | Meaning | Typical direction |
|---|---|---|
| Low instructions-per-cycle with high cache-miss rate | Memory-bound; waiting on data | Improve locality, data layout, blocking, prefetch-friendly access |
| High branch-miss rate in a hot loop | Unpredictable branches | Restructure data (sort, partition), branchless forms where it measurably helps |
| High IPC but still slow | Doing too much work | Reduce work: algorithm, caching, batching |
| Scalar code where vector units could run | Missed vectorization | Check compiler vectorization reports; simplify loops; consider libraries before intrinsics |
| Time in the kernel | System-call or I/O overhead | Batch, buffer, reduce syscalls |

Counter names and availability vary by CPU, OS, and virtualization. Many cloud VMs hide hardware counters; say so and fall back to sampling.

## 5. Vectorization and SIMD

- Let the compiler and optimized libraries do it first (vectorized array libraries, optimized BLAS, standard algorithms).
- Check whether the compiler vectorized the hot loop using its report flags; fix obstacles (aliasing, loop-carried dependencies, non-contiguous access) before hand-writing intrinsics.
- Hand-written SIMD and target-specific flags raise portability and precision questions: AMBER ([risk-classification](../core/risk-classification.md)), and floating-point results may change ([validation-rules](../core/validation-rules.md)).
- Runtime CPU-feature dispatch is needed when shipping binaries to unknown hardware.

## 6. Pitfalls

- Profiling a debug build, or a build without symbols.
- Profiling a tiny input that hides algorithmic cost.
- Optimizing a function with low self time because it "looks" slow.
- Ignoring that the profiler itself adds overhead; confirm gains in an unprofiled benchmark.
- Treating a counter as truth in a noisy or virtualized environment.
- Inlining hides functions; consider inlining-aware views before concluding.

## 7. Safety

Profiling a developer-run process is GREEN. Attaching to production processes is RED. Running with elevated privileges or enabling kernel tracing on shared hosts needs approval (AMBER at minimum). Installing system profilers needs approval.
