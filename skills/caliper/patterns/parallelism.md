# Parallelism and Concurrency Patterns

Fixes and design guidance for using multiple cores or overlapping waiting time. Parallelism is not free: it adds overhead, contention, memory use, and correctness risk. Measure scaling first with [profiling/concurrency](../profiling/concurrency.md). Introducing or restructuring concurrency is AMBER ([risk-classification](../core/risk-classification.md)).

## 1. Choose the right kind

| Workload | Prefer | Notes |
|---|---|---|
| Waiting on I/O (network, disk, database) | Asynchronous I/O or a bounded thread pool; overlap independent calls | Bound concurrency to what the dependency can handle |
| CPU-bound, divisible work | Data parallelism across cores (threads, or processes where the runtime restricts threads) | Task size must outweigh scheduling overhead |
| Pipeline of stages | Bounded queues between stages | Backpressure to prevent unbounded memory |
| Many independent small tasks | Batch into chunks; a pool with sensible size | Avoid one task per tiny item |
| GPU or accelerator work | Batching and asynchronous overlap of copies and compute | See [profiling/gpu](../profiling/gpu.md) |

First ask whether a better algorithm, batching, or caching removes the need ([algorithmic-complexity](algorithmic-complexity.md), [caching](caching.md)).

## 2. Design rules

- **Size pools by workload:** CPU-bound work near the core count; I/O-bound work limited by downstream capacity, not by how many threads the machine can create.
- **Bound everything:** queues, pools, in-flight requests. Unbounded concurrency causes overload and memory blowups.
- **Backpressure and load shedding:** when downstream is slow, slow or reject upstream rather than queueing without limit.
- **Granularity:** chunks large enough to amortize overhead, small enough to balance load; consider work stealing where available.
- **Minimize shared mutable state:** prefer immutable data, message passing, or per-worker state merged at the end.
- **Reduce critical sections:** hold locks only for the minimum, never across I/O or slow computation; avoid nested locks (deadlock risk); use consistent lock ordering.
- **Avoid false sharing:** separate or pad per-thread hot data.
- **Reductions:** combine per-worker partial results; remember floating-point reassociation changes results ([validation-rules](../core/validation-rules.md)).
- **Cancellation, timeouts, and error propagation** must keep working; partial failures must be handled as before.
- **Determinism:** if output order or results were deterministic, either preserve that (ordered merge) or get approval to change it.

## 3. Common anti-patterns

| Anti-pattern | Why it hurts |
|---|---|
| Threads-per-request or per-item without bound | Memory, scheduling overhead, overload |
| Parallelizing tiny tasks | Overhead exceeds the work |
| One global lock around everything | Serializes; scaling flat |
| Locking across I/O | Long hold times, convoy effects |
| Increasing pool size to cure slowness | Moves the queue; can overload the database |
| Spinning instead of blocking | Burns CPU, hides waiting |
| Blocking calls inside async code | Starves the event loop or executor |
| Oversubscription (library threads times your threads) | Context-switch storms |
| Ignoring memory bandwidth limits | More cores, no speedup |

## 4. Runtime constraints

Some runtimes limit thread parallelism (a global interpreter lock in some Python builds, single-threaded event loops in JavaScript). Use processes, worker threads, native libraries that release the lock, or asynchronous I/O accordingly; see the [language modules](../languages/python.md).

## 5. Procedure

1. Establish the serial baseline and its profile.
2. Show the parallelizable fraction (Amdahl bound) and that waiting or CPU work dominates.
3. Propose the design (units of work, pool sizing, bounds, error handling, ordering) in a [proposal](../templates/optimization-proposal.md); get approval (AMBER).
4. Implement minimally; test correctness with race detectors, stress, and deterministic-output comparison.
5. Measure speedup and efficiency at several worker counts, tail latency, and memory.
6. Keep a switch or small diff so the change is easy to revert.

## 6. Pitfalls

- Declaring success on a short run without a race detector or stress test.
- Benchmarking on a machine with a different core count than production.
- Using more workers than the hardware or the dependency supports.
- Introducing nondeterministic output ordering unnoticed.
- Losing exceptions or cancellation inside worker tasks.
