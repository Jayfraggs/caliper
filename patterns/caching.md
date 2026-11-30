# Caching

Caching trades memory and complexity for speed. It is the most common source of subtle correctness bugs in performance work. Cache what is expensive to produce and read far more often than it changes; caching an already-cheap operation adds a failure mode for no gain.

## 1. Decide whether to cache

| Question | If no |
|---|---|
| Is the operation measurably expensive (profile or trace)? | Do not cache |
| Is the same result requested repeatedly with the same inputs? | Do not cache |
| Is the result allowed to be slightly stale? How stale? | Do not cache, or cache only immutable data |
| Can the key capture **every** input that changes the result? | Do not cache |
| Is the cache size bounded and the memory affordable? | Add bounds first |

Pure functions with immutable inputs are the safest case (often GREEN when bounded). Cross-user, cross-request, or shared caches change system behavior and are AMBER ([risk-classification](../core/risk-classification.md)).

## 2. Layers

In-process memoization (fast, per-instance, lost on restart); shared cache service (consistent across instances, network hop); HTTP caching and CDN (browser and edge); database and query caches; precomputed or materialized results; build and dependency caches. Pick the lowest layer that meets the need.

## 3. Correctness checklist

- **Key completeness:** include every input affecting the result (tenant, user, locale, permissions, feature flags, version, parameters). A key that omits the viewer can serve one user's data to another.
- **Invalidation or expiry:** choose one strategy (time-to-live, event-based invalidation, versioned keys) and state the acceptable staleness window.
- **Never cache what must be fresh:** balances, permissions, inventory at checkout, security decisions.
- **Mutable values:** cached objects must not be mutated by callers; store immutable values or copies.
- **Negative results:** decide whether to cache misses or errors, with short lifetimes; do not cache failures permanently.
- **Consistency across instances:** local caches can diverge; shared caches need coordinated invalidation.
- **Security:** do not cache secrets or personal data in shared or long-lived places without review.

## 4. Operational behavior

- **Bounded size and eviction** (LRU or similar). An unbounded cache is a memory leak.
- **Stampede protection:** when a hot key expires, many requests recompute together. Coalesce concurrent misses into one computation, serve stale while refreshing, or add jittered expirations.
- **Cold start:** an empty cache after deploy can overload the backend; consider warming and rate limits.
- **Hit-rate monitoring:** measure hit ratio, latency saved, and memory used. A cache with a low hit ratio costs more than it saves.
- **Failure modes:** the system must work (more slowly) if the cache is unavailable; do not make the cache a hard dependency unless intended.

## 5. Procedure

1. Show with a trace or profile that the target operation is expensive and repeated.
2. Write down the key, staleness window, invalidation, size bound, and failure behavior (use the [proposal template](../templates/optimization-proposal.md)).
3. Classify the tier; ask if AMBER.
4. Implement; test hits, misses, expiry, invalidation, concurrent access, and isolation between users.
5. Measure end-to-end latency, backend load, hit ratio, and memory, under realistic traffic patterns (not only repeated identical requests).

## 6. Pitfalls

- Benchmarks with 100% hit rate that no real traffic will see.
- Caching so close to the source that no overhead was saved.
- Invalidation scattered in many places, so some are missed.
- Different serialization or versions between writer and reader in shared caches.
- Time-to-live equal across keys causing synchronized expiry.
