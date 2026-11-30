# Database Optimization

Fixes for slow queries, excessive round trips, and connection problems. Diagnose first with [profiling/database](../profiling/database.md). Work on development or staging data volumes that resemble production. Production schema or infrastructure changes are RED ([risk-classification](../core/risk-classification.md)).

## 1. Order of fixes (least to most invasive)

1. Remove or batch queries (application level).
2. Fetch only what is needed (columns, rows, pagination).
3. Rewrite the query.
4. Add or adjust an index (via reviewed migration).
5. Schema or data-model changes.
6. Infrastructure and configuration (pooling proxies, replicas, instance sizing, parameters).

## 2. Application-level patterns

| Problem | Fix | Cautions |
|---|---|---|
| **N+1 queries:** one query per row in a loop | Eager loading or a join; fetch related rows with one `IN (...)` query; batch loaders | Result shape and duplicates; memory for large joins; chunk very large id lists |
| **Chatty access:** many tiny statements | Combine statements; use set-based operations instead of per-row updates | Transaction size and lock duration |
| **Over-fetching:** `SELECT *`, loading whole objects | Select needed columns; projections; avoid loading large columns unless required | ORM lazy-loading behavior |
| **Unbounded result sets** | Pagination with a limit and stable ordering | Deep `OFFSET` pagination is slow; keyset (seek) pagination avoids it but changes the API shape |
| **Repeated identical queries per request** | Per-request memoization, then cache if justified ([caching](caching.md)) | Staleness and isolation |
| **Row-by-row inserts** | Bulk insert or copy facilities; batching in transactions | Error handling and partial failure |
| **Large transactions held open** | Shorter transactions; do non-database work outside them | Atomicity requirements |
| **Connection exhaustion or churn** | One pool per process, sized so (instances x max connections) stays under the server limit; reuse connections; a connection-multiplexing proxy for many short-lived clients | Larger pools shift the queue to the database; find what holds connections |

## 3. Query and index patterns

- **Read the plan before changing anything.** A "slow query" might be a missing index, a non-sargable predicate, stale statistics, a bad join order, or too many rows returned.
- **Index for the query's shape:** equality columns first, then the range or sort column; covering indexes when they remove table lookups; partial indexes for rare values; expression indexes when the query applies a function to a column.
- **What a plain index will not fix:** low-selectivity filters (most rows match), a leading wildcard in `LIKE`, a function or cast applied to the indexed column, mismatched types, queries returning most of the table.
- **Every index costs writes and storage.** State the write cost; check for redundant indexes.
- **Stale statistics** cause bad plans: refresh statistics rather than adding indexes.
- **Set-based over procedural:** do the work in one statement where possible; avoid row-by-row loops inside the database.
- **Pagination and sorting:** make sure sort columns are indexed to avoid large sorts.
- **Prove it:** capture plan and timing before and after on realistic data volume; an index that does not change the plan is a revert.

## 4. Correctness

Rewrites must return the same rows, same duplicates, same ordering where ordering matters, and handle NULLs identically. Changes to isolation level, locking, or transaction scope alter semantics (AMBER or RED). Batched writes must preserve error and rollback behavior. Test with an oracle: run old and new queries on the same data and compare result sets.

## 5. Approval map

| Action | Tier |
|---|---|
| Fix N+1 in application code with identical results | GREEN |
| Query rewrite verified equal on test data | GREEN (AMBER if semantics could differ) |
| Add an index in a migration file for review | AMBER |
| Apply an index or schema change to a production database | RED |
| Change database parameters, add replicas, resize instances | RED |
| Introduce a cache layer for query results | AMBER |

Never run schema changes, data migrations, or maintenance operations against production on the agent's own initiative. Present the opportunity, risks, and rollback, then ask ([risk-classification](../core/risk-classification.md)).

## 6. Pitfalls

- Adding an index without a plan before and after.
- Optimizing the single slowest query when a cheap query runs thousands of times per request.
- Testing on a tiny dataset or a warm cache and extrapolating.
- Over-eager loading that pulls huge object graphs.
- Fixing symptoms with bigger pools or instances.
