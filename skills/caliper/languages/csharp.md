# C# and .NET

Modern .NET has strong profiling and benchmarking tools and many allocation-saving constructs. Performance work centers on allocations and GC, async correctness, database access, and measuring with the right harness.

## 1. Common bottlenecks

- Allocation-heavy code: LINQ chains and closures in hot paths, string concatenation and formatting, boxing of value types, large temporary arrays and lists.
- Async misuse: sync-over-async blocking (`.Result`, `.Wait()`), unnecessary `async` state machines in tight loops, unbounded parallel tasks, thread-pool starvation.
- Database access: N+1 queries with ORMs, missing `AsNoTracking` on read-only queries where appropriate, over-fetching, chatty calls.
- Serialization and reflection overhead; regex construction in hot paths.
- GC pressure and pauses; wrong GC mode for the workload.
- Startup time and JIT cost.

## 2. Profiling tools

| Tool | Use when |
|---|---|
| `dotnet-counters` | Live runtime counters: GC, allocation rate, thread pool, exceptions |
| `dotnet-trace` | Sampling CPU traces and event traces; view in PerfView, Visual Studio, or other viewers |
| PerfView | Deep CPU, allocation, and GC analysis on Windows |
| `dotnet-gcdump` and `dotnet-dump` | Heap composition and dump analysis |
| Visual Studio Profiler or JetBrains tools | IDE-integrated CPU, memory, and database profiling |
| EventPipe and OpenTelemetry | Tracing in services |

## 3. Benchmarking tools

**BenchmarkDotNet** is the standard: it handles warm-up, multiple processes, statistics, and optionally reports allocations and GC counts with the memory diagnoser. Run in Release configuration, without a debugger attached. Report mean or median with error and the allocated bytes per operation.

## 4. Optimization opportunities

1. Algorithms and data structures; hoist invariants; avoid repeated enumeration of deferred sequences.
2. Reduce allocations: `Span<T>`, `Memory<T>`, `stackalloc` for small buffers, `ArrayPool<T>`, `StringBuilder`, avoiding LINQ in hot paths, `struct` types where appropriate (with attention to copying cost and boxing), `ValueTask` in measured cases.
3. Async: remove sync-over-async blocking, propagate cancellation, use `ConfigureAwait` appropriately where the library guidelines apply, bound parallelism.
4. Database: projection, batching, eager loading or joins instead of N+1, compiled queries where measured ([patterns/database-optimization](../patterns/database-optimization.md)).
5. Serialization: source-generated serializers instead of reflection (a dependency/config change: AMBER).
6. Startup and runtime: tiered compilation and tiered PGO settings, ReadyToRun, or Native AOT for startup-sensitive apps; these are build/runtime changes (AMBER) with feature trade-offs (reflection limits in AOT).
7. GC mode (Server versus Workstation, concurrent GC) and heap limits: AMBER; measure throughput, pause, and memory together.

## 5. Runtime considerations

- Tiered JIT: methods start with quick code, then are re-JITted when hot; warm-up matters in benchmarks.
- The runtime reads container limits; verify the effective CPU and memory limits.
- `struct` copying can cost more than reference allocation for large structs; measure.
- Exceptions are expensive when thrown frequently; do not use them for control flow in hot paths.

## 6. Common mistakes

- Benchmarking Debug builds or with a debugger attached; hand-written stopwatch loops instead of BenchmarkDotNet.
- Blocking on async calls under load, starving the thread pool.
- Replacing LINQ everywhere with loops without profiling.
- Overusing `Parallel.ForEach` for small or I/O-bound work.
- Pooling objects without resetting state, leaking data between uses.

## 7. Correctness and safety

Span and pooled-buffer code is easy to get wrong: verify lengths, lifetime, and clearing of sensitive data. Changing sequential to parallel code can change ordering and exception aggregation. Async changes can alter synchronization context and exception behavior. Floating-point results can differ across hardware paths when using intrinsics or vectorized APIs; verify tolerances ([validation-rules](../core/validation-rules.md)).

## 8. Example workflow

1. BenchmarkDotNet baseline for the suspected method with the memory diagnoser; save results.
2. `dotnet-counters` during a realistic run to see allocation rate and GC counts; `dotnet-trace` for CPU.
3. Remove the dominant allocation or CPU cost (for example a LINQ pipeline in an inner loop) with a single change; keep the old implementation as the test oracle.
4. Run tests; re-run BenchmarkDotNet with identical configuration; compare time and allocations.
5. Record the result; add the benchmark to the project's benchmark suite.
