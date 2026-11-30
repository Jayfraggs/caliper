# Memory and Allocation Patterns

Fixes for allocation churn, excess copying, high peak memory, leaks, and GC pressure. Find the problem first with [profiling/memory](../profiling/memory.md).

## 1. Principle

Fewer allocations and fewer copies usually mean less CPU, less GC work, and better cache behavior. Do not trade away clarity or correctness without evidence; allocation fixes that complicate lifetimes carry safety risk.

## 2. Patterns

| Problem | Fix | Cautions |
|---|---|---|
| Allocation inside hot loops | Hoist the allocation out; reuse a buffer; clear and refill | Stale data in reused buffers; aliasing; thread safety |
| Collections grown incrementally | Reserve or pre-size capacity when the size is known | Over-reserving wastes memory |
| String building by concatenation | Builders, writers, or join on a collection | Encoding and newline behavior unchanged |
| Needless copies (pass-by-value, defensive copies, slicing that copies) | Pass references or views, borrowed slices, spans, memory views | Lifetime and mutation: callers may modify shared data |
| Intermediate collections in pipelines | Iterators, generators, streaming; fuse stages | Single-use semantics; laziness changes when side effects run |
| Whole-file or whole-result materialization | Stream, chunk, paginate | Ordering and transactional behavior |
| Many small objects | Pack into arrays or structs of arrays, flyweights, object pools in measured cases | Pools add bugs (state leakage); only for proven hot spots |
| Unbounded caches, maps, queues | Size limits, eviction (LRU or similar), TTL, weak references where safe | Hit-rate changes; correctness if evicted data was required |
| Retained references (listeners, closures, globals, caches) | Unregister, scope narrowly, clear on lifecycle end | Behavior if something depended on retention |
| Boxing and wrapper types | Primitive or specialized collections | API changes |
| Large temporaries in numeric code | In-place operations, output arguments, chunked processing | Aliasing and in-place hazards |
| Fragmentation | Arena or region allocation, size classes, reuse of large buffers | Complexity |
| High GC pause times | Reduce allocation rate first; then tune collector or heap (AMBER) | Memory, throughput, and latency change together |

## 3. Arena, pool, and reuse patterns

Use only when allocation shows up in a profile as a real cost:

- **Buffer reuse:** per-thread or per-request scratch buffers; reset on each use.
- **Object pools:** helpful for expensive-to-create or very frequently allocated objects; ensure reset, bounded size, and no use-after-release.
- **Arenas or regions:** allocate many short-lived objects together and free at once; suited to request-scoped work.
- Ownership must be clear: who may hold a reference after release?

## 4. Memory-for-speed trade-offs

Caching and precomputation raise memory. Check container or device limits, peak versus steady state, and the effect on GC. Quantify the cost; substantial trade-offs are AMBER ([risk-classification](../core/risk-classification.md)).

## 5. Procedure

1. Profile to identify the top allocation sites and whether the problem is peak size, churn, or retention.
2. Pick the least invasive fix for the dominant site.
3. Keep behavior identical; test with the oracle and with repeated and concurrent calls (reuse bugs appear on the second call).
4. Re-measure peak memory, steady state, allocation rate, **and speed**.
5. Record the trade-offs.

## 6. Pitfalls

- Pooling everything, including cheap short-lived objects, making code slower and buggier.
- Reusing buffers that are still referenced elsewhere.
- Clearing sensitive data: reuse can leak data between users; zero or reinitialize when needed.
- Memory fixes that raise CPU or latency unnoticed.
- Declaring a leak fixed because RSS dropped once; verify the trend over repeated runs.
