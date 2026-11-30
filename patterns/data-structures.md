# Data Structures and Layout

Choosing structures by access pattern and layout by how the hardware reads memory.

## 1. Choose by operation mix

| Need | Usually good | Watch for |
|---|---|---|
| Fast membership and lookup by key | Hash set or map | Hash cost, memory overhead, loss of ordering, untrusted keys (collision attacks) |
| Ordered iteration, range queries, nearest key | Balanced tree or sorted array with binary search | Pointer-chasing; for read-mostly data a sorted contiguous array is often faster |
| Append and iterate | Dynamic array or vector | Pre-size when the count is known; avoid middle inserts |
| Queue or double-ended queue | Ring buffer or deque | Do not use a plain array's front removal in loops |
| Priority access | Heap | Updates of arbitrary elements may need an indexed heap |
| Many small unique-ish sets of integers | Bitsets | Sparse universe waste |
| Prefix and string-key lookups | Trie or radix tree | Memory overhead |
| Frequent concatenation and slicing of text | Rope or builder patterns | Complexity |
| Approximate membership at huge scale | Probabilistic filters | Semantic change: false positives (AMBER) |
| Disjoint set operations | Union-find | Path compression details |

Benchmarks on your sizes beat folklore. Standard library structures are usually well tuned; replace them only on evidence.

## 2. Layout and locality

CPUs fetch memory in cache lines. Predictable, contiguous access is far cheaper than scattered access.

- **Prefer contiguous storage** (arrays, vectors) over pointer-linked nodes for hot data.
- **Struct-of-arrays versus array-of-structs:** if a loop touches one or two fields of many records, storing each field in its own array reads fewer bytes. If it touches all fields of one record at a time, array-of-structs is fine.
- **Keep hot fields together and small:** shrink element sizes (narrower integer types where range is guaranteed, packed flags), but check correctness (overflow) and alignment.
- **Iterate in memory order:** row-major versus column-major loop order matters for matrices and images.
- **Blocking and tiling** for large traversals so working sets fit in cache.
- **Avoid false sharing** (distinct threads writing to adjacent variables on one cache line): pad or separate per-thread data ([concurrency](../profiling/concurrency.md)).
- **Indirection costs:** each pointer hop can be a cache miss; flatten nested containers, use indices into arrays instead of pointers where appropriate.

## 3. Managed and high-level runtimes

Object headers, boxing, and references inflate memory and hurt locality: primitive-specialized collections, typed arrays, packed numeric buffers, and columnar formats can reduce both memory and time. Check [memory-allocation](memory-allocation.md) for the allocation side and the language module for specifics.

## 4. Memory-for-speed trade-offs

Indexes, caches, precomputed tables, and denormalized copies spend memory to save time. Quantify added memory and update cost; bound size; plan invalidation. Substantial trade-offs are AMBER ([risk-classification](../core/risk-classification.md)).

## 5. Procedure

1. Identify the dominant operations and sizes from the profile.
2. Choose a candidate structure and write why (mechanism, not folklore).
3. Benchmark old versus new at realistic sizes, including small ones and worst-case distributions.
4. Check semantics: iteration order, uniqueness, stability, equality and hashing behavior, thread-safety, and null handling.
5. Verify with the oracle; measure memory as well as time.

## 6. Pitfalls

- Switching to a hash map and silently changing output order that downstream code or tests rely on.
- Optimizing layout in cold code.
- Packing data so tightly that unaligned or sub-word access costs more.
- Sharing mutable structures across threads without a plan.
- Using a more complex structure for a collection that never exceeds a few dozen elements.
