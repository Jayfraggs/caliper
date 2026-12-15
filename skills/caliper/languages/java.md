# Java and the JVM

Covers Java and other JVM languages (Kotlin, Scala). The JVM's JIT, garbage collectors, and class loading make **how** you measure as important as what you change.

## 1. Common bottlenecks

- Excess allocation and boxing (`Integer` in collections, streams over primitives), string concatenation and formatting in loops, regex recompilation.
- Inefficient collections or algorithms (linear scans, `List.contains` in loops).
- Lock contention and over-synchronization; thread pool misconfiguration; blocking calls on shared pools.
- N+1 queries and chatty ORM use; serialization cost (reflection-heavy mappers).
- GC pressure and pauses; oversized heaps or default heap in containers.
- Slow startup and class loading; warm-up effects mistaken for steady state.

## 2. Profiling tools

| Tool | Use when |
|---|---|
| Java Flight Recorder (JFR) with JDK Mission Control or other viewers | Low-overhead CPU, allocation, lock, and GC events on running JVMs (enable with the `-XX:StartFlightRecording` option or `jcmd`) |
| async-profiler | Accurate CPU, allocation, and wall-clock flame graphs; works without safepoint bias |
| `jcmd`, `jstack` | Thread dumps, heap info, triggering JFR or heap dumps |
| GC logs (`-Xlog:gc*`) | Pause times, frequency, heap sizing |
| Eclipse MAT or similar | Heap dump retention analysis |
| VisualVM, IDE profilers | Quick local investigation |

## 3. Benchmarking tools

**JMH** (Java Microbenchmark Harness) is the standard for microbenchmarks: it handles warm-up iterations, forks, and dead-code elimination (via `Blackhole`). Use `@Warmup`, `@Measurement`, and `@Fork` deliberately and report the error figures. For services, use end-to-end load tools ([benchmarks/load-testing](../benchmarks/load-testing.md)). Never trust hand-rolled `System.nanoTime` loops for small code.

## 4. Optimization opportunities

1. Algorithm and data structure: appropriate collections, primitive-specialized structures when boxing is measured to matter, avoiding repeated work.
2. Reduce allocation: reuse buffers and builders, avoid intermediate streams in hot paths (streams are fine elsewhere), pre-size collections.
3. Database and I/O: batching, fetch joins or query rewrites instead of lazy N+1, connection pool sizing ([patterns/database-optimization](../patterns/database-optimization.md)).
4. Concurrency: right-size pools by workload, reduce lock scope, use concurrent collections or lock-free structures where measured, consider virtual threads for blocking I/O-heavy code only after checking pinning and library support (AMBER).
5. GC and heap settings: only after reducing allocation; change one setting at a time and measure throughput, pauses, and memory (AMBER).
6. Startup: class-data sharing, lazy initialization, trimming dependencies; ahead-of-time or native-image approaches are major changes (AMBER).

## 5. Runtime considerations

- JIT warm-up: code starts interpreted, gets compiled in tiers, and can be inlined or deoptimized. Benchmark steady state after warm-up and report startup separately.
- Escape analysis can remove allocations in some cases; do not assume it for hot paths without checking.
- Container awareness: ensure the heap and thread counts respect container limits.
- Safepoint bias affects some profilers; prefer JFR or async-profiler.
- Choice of collector and its settings change throughput, latency, and memory together.

## 6. Common mistakes

- Microbenchmarks without JMH, or with too little warm-up or no forks.
- Tuning GC flags before fixing allocation.
- Declaring a win from the first minutes after startup.
- Making things parallel without bounding concurrency or pool sizes.
- Caches without eviction, causing heap growth.

## 7. Correctness and safety

`HashMap` and `HashSet` iteration order is not guaranteed; changing structures can reveal hidden order dependencies. Thread-safety changes need review and stress testing. Floating-point behavior is generally deterministic on the JVM but changing algorithms or parallel reductions alters results. Preserve transactional semantics and exception behavior in database changes.

## 8. Example workflow

1. JMH baseline for the suspect method (with warm-up, forks); save the raw output.
2. JFR or async-profiler on a representative run; identify the allocation or CPU hotspot.
3. Make one change (for example replacing repeated regex compilation with a precompiled pattern); verify with unit tests and a differential test.
4. Re-run JMH with identical settings; compare score and error; confirm with an end-to-end measurement if the method is on a request path.
5. Record the result; add a regression guard.
