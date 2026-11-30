# Concurrency and Parallelism Profiling

Use when threads or processes do not scale, latency suffers under contention, queues grow, or you are considering adding concurrency. Adding concurrency does not automatically improve performance: it adds overhead, contention, and correctness risk.

## 1. First question: is concurrency the right lever?

Check [patterns/parallelism](../patterns/parallelism.md) before measuring scaling. A faster algorithm, batching, or caching usually beats parallelizing a wasteful program. Introducing or restructuring concurrency is AMBER ([risk-classification](../core/risk-classification.md)).

## 2. Measure scaling

1. Run the workload with 1, 2, 4, ... N workers (threads or processes) on the same input and machine state.
2. Compute speedup (`time(1) / time(n)`) and efficiency (`speedup / n`).
3. Flat or declining speedup indicates a serial section, contention, memory bandwidth limits, or overhead. Amdahl's law bounds the best case by the serial fraction.
4. Repeat per runtime configuration that matters (pool sizes, GC settings).

## 3. Tools by question

| Question | Tool |
|---|---|
| Where do threads wait? | Off-CPU/wall-clock profiles: `perf` off-CPU analysis, async-profiler wall mode (JVM), Go `pprof` block and mutex profiles and `go tool trace`, `dotnet-trace`, `py-spy` with idle threads shown, thread dumps (`jstack`, `jcmd Thread.print`, `py-spy dump`) |
| Is there lock contention? | Mutex/lock profilers (Go mutex profile, JFR lock events, `perf lock`, VTune threading analysis), counting lock hold and wait times |
| Is there false sharing? | `perf c2c` on Linux x86 to find hot shared cache lines; compare per-thread counters padded versus packed |
| Is the scheduler the problem? | Context-switch counts (`pidstat -w`, `perf stat -e context-switches`), run-queue length, thread counts versus cores |
| Are queues growing? | Queue depth and wait-time metrics; time-in-queue versus time-in-service |
| Is it a race or deadlock? | Race detectors (TSan, `go test -race`), thread dumps showing cycles, stress tests with varied timing. Do not benchmark with race detectors on. |

## 4. Typical findings

| Finding | Meaning | Direction |
|---|---|---|
| One lock held across slow work (I/O, allocation) | Serialization point | Narrow the critical section; copy-then-process; sharding; read-write locks where reads dominate and are measured to help |
| Many threads, high context switches, flat throughput | Oversubscription | Size pools by workload type (CPU-bound near core count; I/O-bound bounded by dependency capacity); use async I/O |
| Per-thread counters in adjacent memory | False sharing | Pad or align to cache lines; per-thread accumulation then combine |
| Work imbalance (some workers idle) | Uneven partitioning | Smaller chunks or work stealing |
| Unbounded queue, rising latency | No backpressure | Bounded queues, load shedding, admission control |
| Parallel version slower than serial | Overhead exceeds work per task | Larger task granularity; batch; stay serial for small inputs |
| Global interpreter or runtime lock limits threads | Runtime constraint | Processes, native extensions that release the lock, async I/O; see the language module |

## 5. Procedure

1. Establish the serial baseline and the scaling curve.
2. Find where workers wait or fight (profiles above).
3. Fix the biggest serialization point first; re-measure scaling.
4. Validate correctness: race detectors, stress tests, deterministic-output comparison where output was deterministic.
5. Report speedup and efficiency by worker count, plus tail latency and memory (more workers usually means more memory).

## 6. Pitfalls

- Benchmarking on a machine with fewer cores than the production target, or with hyperthreads counted as full cores.
- Judging by CPU utilization alone: spinning locks look "busy".
- Raising pool sizes to hide a slow dependency, moving the queue to a worse place.
- Introducing nondeterminism or ordering changes that callers relied on.
- Relying on timing to hide a race; absence of failures in a short test is not proof.

## 7. Safety

Concurrency changes can introduce data races and deadlocks that tests miss. Require race-detector runs and review. Treat architecture changes as AMBER.
