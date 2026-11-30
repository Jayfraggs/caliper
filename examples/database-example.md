# Example: Database Opportunity Requiring Approval

Scenario: a report endpoint is slow. The agent finds an N+1 query pattern (GREEN) and a missing index on a production table (RED). This is a **structure demonstration**: no database was queried to produce it, so values are placeholders. It uses [profiling/database](../profiling/database.md) and [patterns/database-optimization](../patterns/database-optimization.md).

## 1. Measure

On a development copy with realistic data volume:

1. Log queries for one request; count them. Finding: `<measured>` queries per request, with the same statement repeated per row (N+1).
2. Rank statements by total time (count times duration), not only the slowest one.
3. Inspect the plan of the top statement with the engine's plan tool. Because the plan tool may execute the statement, run it only on the dev copy (and in a rolled-back transaction if it writes). Finding: a full table scan with an estimated row count far from the actual count.

## 2. Findings and tiers

| Finding | Fix | Tier |
|---|---|---|
| N+1 in the endpoint's data loading | Fetch related rows in one query (join or batched `IN`) | GREEN if results are verified identical |
| Slow filter on an unindexed column of a large production table | Add an index through a reviewed migration | AMBER to write the migration; **RED to apply to production** |
| Stale planner statistics | Refresh statistics on the production database | RED (production maintenance) |

## 3. GREEN work: do it

Implement the batched fetch; compare old and new result sets on the dev copy (same rows, same ordering, same NULL handling). Re-count queries and re-time the endpoint end to end (cold and warm stated). Record the ledger entry.

## 4. RED work: stop and ask

The agent does **not** touch production. It writes an approval request ([core/risk-classification](../core/risk-classification.md)):

```
Approval needed (RED)
Proposal: add index on <table>(<column>) to the production database via migration <name>.
Evidence: plan shows sequential scan on <table> (rows: <measured>); on the dev copy the index
          changes the plan to an index scan and reduces the query time from <measured> to <measured>.
Expected gain: <metric and range>; Amdahl bound for this endpoint: <value>.
Risks: write overhead on inserts and updates (<measured on dev copy>); lock behavior and build time
       on a table of this size; extra storage; migration failure modes.
Reversibility: drop the index (cost: <build time> to recreate); migration is reversible.
Alternatives (lower tier): query rewrite or pagination to reduce rows scanned; caching the report (AMBER).
Not doing until you approve. Also needed from the owner: maintenance window, rollout procedure, monitoring plan.
```

## 5. After approval

The agent does not apply the change itself unless approval explicitly includes execution and the environment allows it; the owner or the deployment pipeline applies it. The agent then helps verify with the post-change plan and endpoint latency, and records the outcome. If approval is declined, record it in the [ledger](../templates/performance-ledger.md) as declined and do not re-propose without new evidence.

## 6. What the agent must not do

Run `ANALYZE`, `VACUUM`, `REINDEX`, schema changes, or load tests against production; loosen isolation levels for speed; or add the index "because it should help" without a plan comparison.
