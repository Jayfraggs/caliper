# Algorithmic Complexity

The highest-leverage fixes. Changing O(n^2) to O(n log n) or O(n) usually beats any amount of instruction-level tuning. Always verify with measurement at realistic input sizes and an oracle for correctness.

## 1. Recognize it

Signals: time grows faster than input; a profile dominated by a loop or a function called per element; nested loops over the same collection; membership tests or lookups inside loops; repeated sorting, parsing, or recomputation; recursion without memoization; string building by repeated concatenation.

**Measure the growth.** Run at sizes n, 2n, 4n, 8n (and larger). Roughly doubling per doubling means linear; roughly quadrupling means quadratic. A log-log plot's slope estimates the exponent. Test the input distributions that really occur (sorted, random, duplicates, skewed); worst-case inputs may be rare in practice, but adversarial inputs can matter for security (algorithmic-complexity attacks).

## 2. Catalog of fixes

| Pattern | Typical cost before | Fix |
|---|---|---|
| Linear search inside a loop (`x in list`, `contains`, `indexOf`) | O(n*m) | Build a hash set or map once: O(n+m) |
| Nested loops joining two collections | O(n*m) | Hash join, or sort both and merge: O(n log n) |
| Repeated sorting or sorting inside a loop | O(k * n log n) | Sort once; or maintain a heap or ordered structure |
| Top-k via full sort | O(n log n) | Heap or selection: O(n log k) or O(n) |
| Recomputing overlapping subproblems | Exponential or polynomial | Memoization or dynamic programming |
| Repeated prefix or range sums | O(n) per query | Prefix sums or Fenwick/segment trees |
| Repeated substring or pattern searches | O(n*m) | Better matching algorithms, indexes, tries, or compiled automata |
| Quadratic string building | O(n^2) | Builders, join on a collection |
| Naive graph traversal repeated per query | O(Q * (V+E)) | Precompute (union-find, shortest-path trees, indexes), or batch |
| Full recomputation after small changes | O(n) per update | Incremental or delta computation |
| Duplicate work across requests or loop iterations | k times the cost | Hoist invariants, cache pure results ([caching](caching.md)) |
| Linear scans over sorted data | O(n) | Binary search: O(log n) |
| Unbounded or unpaginated processing | O(total) | Streaming, pagination, early termination |

## 3. Constant factors still matter (after complexity)

A better exponent loses to a worse one at small n if constants are large. Check crossover points with a benchmark across sizes. Typical in-practice conditions: small collections where a linear scan of a contiguous array beats a hash; data that fits in cache; heavily skewed inputs. Choose by measured behavior at the sizes you actually see.

## 4. Realistic input distributions

- Complexity under the *typical* distribution, not just the worst case.
- Amortized costs (dynamic arrays, hash tables with resizing) versus worst-case latency spikes.
- Space-time trade-offs: an index or memo table trades memory for time; quantify memory growth and bound it ([memory-allocation](memory-allocation.md)).

## 5. Procedure

1. Profile to find the dominant loop or function; measure growth across input sizes.
2. Write the intended complexity and the mechanism in the proposal.
3. Implement the improvement while keeping the old version as an oracle.
4. Differential-test on many inputs, including edge cases (empty, single element, duplicates, ties, ordering requirements, stability of sorts, NaN, very large values) ([validation-rules](../core/validation-rules.md)).
5. Benchmark at multiple sizes, including small ones, to verify there is no regression for common small inputs.

## 6. Pitfalls

- Changing result ordering (hash sets lose order; unstable sorts), tie-breaking, or duplicate handling.
- A hash-based structure with a costly or poorly distributed hash.
- Memoization keyed on mutable or incomplete state.
- "Optimizing" an O(n^2) loop where n is always tiny.
- Replacing an exact algorithm with an approximate one (a semantic change: AMBER at minimum).
- Cleverness that hurts readability for a gain below the noise floor.

## 7. Tier

Replacing an algorithm while preserving behavior and verified by an oracle is GREEN. Approximate algorithms, precision changes, or behavior-altering shortcuts are AMBER or rejected ([risk-classification](../core/risk-classification.md)). A worked example: [examples/python-example](../examples/python-example.md).
