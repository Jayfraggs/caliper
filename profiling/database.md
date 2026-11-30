# Database Profiling

Use for slow queries, many queries per request, lock waits, and connection issues. Fixes are in [patterns/database-optimization](../patterns/database-optimization.md). Run all analysis against development or staging copies. Anything against production data or schema is RED ([risk-classification](../core/risk-classification.md)).

## 1. Find the cost

| Question | Technique |
|---|---|
| Which statements cost the most in total? | Statement statistics (for example PostgreSQL `pg_stat_statements`, MySQL Performance Schema, SQL Server Query Store), slow-query logs, APM query breakdowns |
| How many queries does one request issue? | Per-request query counting, ORM query logging or debug toolbars, tracing spans; count and look for repeated near-identical statements (N+1) |
| Why is one query slow? | The query plan with real execution: PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`, MySQL `EXPLAIN ANALYZE` (where supported), SQLite `EXPLAIN QUERY PLAN`, SQL Server actual execution plans |
| Are we waiting on locks or connections? | Lock-wait views and logs, pool metrics (wait time, size, in-use), `pg_stat_activity`-style views |
| Is the planner misled? | Compare estimated versus actual row counts in the plan; stale statistics produce bad plans |

**Safety note:** `EXPLAIN ANALYZE` *executes* the statement. For `INSERT`, `UPDATE`, `DELETE`, and functions with side effects, run it inside a transaction you roll back, on a non-production copy, or use plain `EXPLAIN`.

## 2. Reading a plan

- Large sequential scans on big tables where a selective filter exists.
- Estimated rows far from actual rows (stale statistics or correlated columns).
- Sorts and hashes spilling to disk; large buffer reads.
- Nested loops with many iterations (often the database form of N+1).
- A function or cast on an indexed column preventing index use.
- Index present but unused: check selectivity, types, and expression mismatches.

## 3. Procedure

1. Capture the statements and counts for a representative operation. Note the dataset size; plans change with data volume, so test on realistic volumes.
2. Rank by total time (frequency times duration), not only by the slowest single query.
3. Inspect plans for the top statements.
4. Propose the least invasive fix: remove redundant queries, batch or join, select only needed columns, paginate, then indexing or query rewrites, then schema changes.
5. Validate results are identical (same rows, same ordering where it matters). Re-capture plans and counts.
6. Measure end-to-end latency and database load, not only the single query.

## 4. Pitfalls

- Adding an index because "it should help", without a plan before and after. Every index costs writes and storage.
- Tuning on a tiny development database.
- Trusting one run: the first run is cold (buffers), later runs warm. State which you measure.
- Ignoring connection pool configuration as a cause of apparent slowness.
- Changing isolation levels or transaction scope for speed; that is a semantic change (AMBER/RED).

## 5. Approval map

| Action | Tier |
|---|---|
| Read plans and statistics on a dev/staging copy | GREEN |
| Rewrite an application query to be equivalent and faster | GREEN with an oracle; AMBER if results could differ |
| Add or change an index in a migration for review | AMBER (RED to apply to production) |
| Schema changes, data migrations, vacuum/reindex on production, parameter tuning on shared servers | RED |
