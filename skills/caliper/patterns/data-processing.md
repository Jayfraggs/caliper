# Data Processing and Serialization

Fixes for slow parsing, large datasets, data movement, and serialization cost. Measure first: many "slow data jobs" are dominated by moving and converting bytes rather than computing.

## 1. Find where the time goes

Split the pipeline into stages (read, decode/parse, transform, encode/serialize, write) and measure each, in time and bytes. The throughput of each stage (MB/s or rows/s) against hardware limits shows which stage is the bottleneck. See [profiling/system-level](../profiling/system-level.md) and [profiling/io-network](../profiling/io-network.md).

## 2. Patterns

| Problem | Fix | Cautions |
|---|---|---|
| Parsing the same data repeatedly | Parse once; reuse the parsed structure; convert to a compact binary or columnar format for repeated use | Format migration; fidelity of conversion |
| Whole dataset loaded into memory | Stream or process in chunks; iterators; bounded batches | Operations that need global state (sorts, joins) need external or incremental strategies |
| Row-by-row processing in high-level languages | Vectorized or bulk operations; columnar engines; push work into the database or compiled kernels | Precision and null handling can differ |
| Many small reads or writes | Buffered I/O; larger blocks; batching | Durability expectations (flush semantics) |
| Slow text formats for big data | Binary or columnar formats with compression suited to the access pattern | Interoperability; schema evolution |
| Verbose serialization (reflection, large field names) | Schema-based or generated serializers; compact encodings; avoid serializing unused fields | Public wire formats are contracts: RED to change |
| Repeated conversion between formats at every stage | Keep one in-memory representation across stages; avoid round-trips | Pipeline structure |
| Needless copies between stages | Zero-copy views and slices where the ecosystem supports them | Lifetime and mutation |
| Sorting or deduplicating the full set repeatedly | Sort once; use hash-based dedupe; incremental maintenance | Stability and ordering semantics |
| Joins by nested loops | Hash or sort-merge joins; indexes; broadcast small sides | Memory use |
| Skewed partitions (distributed jobs) | Better partitioning keys, salting, or rebalancing | Output ordering and determinism |
| Compression on the critical path | Choose the algorithm and level by measured CPU versus bandwidth trade-off | CPU cost, decompression speed |
| Regex and string parsing hot spots | Precompile; simpler parsing; dedicated parsers; avoid backtracking-prone patterns | Match semantics; denial-of-service risk from pathological patterns |

## 3. Serialization notes

- Measure encode and decode time, payload size, and allocation separately; the cheapest format on the wire is not always the cheapest to process.
- Choose by need: human readability, schema evolution, cross-language support, size, speed. Do not change an externally visible format for speed without approval (RED if it is a public contract).
- Validate that round trips preserve values exactly (floating point, large integers, time zones, character encodings, null versus empty).
- Treat untrusted input carefully: size limits and depth limits are security controls, not overhead to remove.

## 4. Large datasets and scaling input size

Test at several sizes to see how time and memory grow ([profiling/scalability](../profiling/scalability.md)). Memory growth proportional to input suggests missing streaming. Time growth beyond linear suggests an algorithmic issue ([algorithmic-complexity](algorithmic-complexity.md)).

## 5. Numerical and statistical data

Vectorization and parallel aggregation can change floating-point results (summation order, fused operations). Define the tolerance first; compare with explicit tolerances ([validation-rules](../core/validation-rules.md)). Lower-precision dtypes and approximate aggregates are semantic changes (AMBER).

## 6. Procedure

1. Measure each stage on a representative dataset (size and shape, including skew and bad records).
2. Optimize the dominant stage at the highest level (avoid doing it, then format, then algorithm, then implementation).
3. Verify output equivalence (checksums or record-level comparison, schema, row counts, null handling).
4. Re-measure throughput, memory, and end-to-end time; record.

## 7. Pitfalls

- Benchmarking on a cached file and ignoring cold-read cost.
- Optimizing parsing when the disk or network is the bottleneck.
- Changing record order or deduplication semantics unnoticed.
- Dropping validation of bad records for speed.
- Testing on clean data when production data has malformed rows, nulls, and extremes.
