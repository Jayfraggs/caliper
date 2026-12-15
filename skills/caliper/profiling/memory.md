# Memory Profiling

Use when peak memory is too high, memory grows over time, GC pauses hurt, or allocation churn slows the program. Covers peak and steady-state use, leaks, fragmentation, allocation rate, retention, copying, and layout.

## 1. Separate the questions

| Question | Metric | Typical tools |
|---|---|---|
| How high does it get? | Peak RSS / peak heap | OS counters (`/usr/bin/time -v` on Linux, Activity Monitor/Instruments on macOS, Task Manager/PerfView on Windows), runtime counters |
| Does it keep growing (leak or unbounded cache)? | Steady-state trend over time or iterations | Repeated measurements; heap snapshots diffed over time |
| Who allocates the most? | Allocation sites, bytes, and counts | Memray, Scalene, tracemalloc (Python); heaptrack, Valgrind Massif (native); Go `pprof` heap/alloc profiles; JFR and async-profiler allocation profiling (JVM); `dotnet-gcdump`/`dotnet-trace` (.NET); Chrome DevTools heap/allocation profiler and `node --heap-prof` (JS); `dhat`/heaptrack (Rust) |
| Why is it still alive? | Retention paths | Heap dump analysis (Eclipse MAT for JVM, DevTools heap snapshot, PerfView, `objgraph` for Python) |
| How much GC time? | Pause times, GC frequency, time-in-GC | GC logs (`-Xlog:gc*` on JVM), `GODEBUG=gctrace=1` (Go), `dotnet-counters`, Node `--trace-gc`, Python `gc` stats |
| Is it fragmentation? | Resident versus live size gap | Allocator stats; compare live bytes to RSS |

## 2. Procedure

1. Measure peak and steady-state memory on a representative workload, separately for startup and steady operation.
2. Look at allocation **rate** (objects or bytes per operation), not only totals. High rate with low peak means churn, which costs CPU and GC time.
3. To find a leak: run the operation repeatedly, force collection where the runtime allows, and compare snapshots. A count that rises monotonically with iterations is retention.
4. Find the allocation site (stack) responsible for the top bytes or counts.
5. Classify: unnecessary copies, temporary objects, large buffers re-created per call, unbounded caches or queues, retained references (listeners, globals, closures), oversized data structures, poor layout.
6. Hand off to [patterns/memory-allocation](../patterns/memory-allocation.md) and [patterns/data-structures](../patterns/data-structures.md).
7. After the fix, re-measure peak, steady state, allocation rate, and the **speed** impact; memory wins can cost time and vice versa.

## 3. Interpreting

- **RSS versus heap:** the process may hold memory the runtime has freed but not returned to the OS. A high RSS is not necessarily a leak. Check whether it plateaus.
- **GC languages:** more garbage means more collection work and larger pauses. Reducing allocation rate often helps latency more than tuning collector flags.
- **Peak versus average:** a short spike (a full-file read, a big join) sets peak; streaming or chunking lowers it.
- **Copy-on-write and shared pages** (forked workers) distort per-process numbers; consider proportional set size where available.
- **Leaks in native code** show up as growth that the managed heap does not explain.

## 4. Tool-selection notes

- Python: `tracemalloc` is in the standard library and good for diffing snapshots; Memray gives native and Python allocation detail with flame graphs and is for Linux and macOS; Scalene combines CPU, memory, and copy volume per line.
- Native: heaptrack and Valgrind Massif attribute allocations to call stacks; Valgrind slows execution heavily, so use small workloads. Sanitizers (AddressSanitizer, LeakSanitizer) find leaks and errors but are not timing tools.
- Prefer sampling or low-overhead allocation profilers on large workloads; full allocation tracking can distort speed and memory.
- Ask before installing system-level tools.

## 5. Pitfalls

- Reading RSS once and calling it a leak.
- Measuring with profiling enabled and reporting its overhead as the program's cost.
- "Fixing" a high peak by adding caches that grow forever.
- Optimizing memory in a way that increases copies or CPU without checking.
- Forgetting memory limits in containers; out-of-memory kills look like crashes.

## 6. Safety

Heap dumps may contain secrets and personal data; store them securely and do not share or commit them. Taking heap dumps from production is RED; from development it is GREEN.
