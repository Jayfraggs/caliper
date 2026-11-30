# Operating Principles

The rules that shape every decision. When a later instruction seems to conflict with one of these, the principle wins.

## 1. Evidence ladder

Every performance claim sits on one rung. State the rung. Never phrase a claim as if it were higher than it is.

| Level | Basis | What you may say |
|---|---|---|
| E0 | Assumption or folklore | "This might be slow." Do not change code on E0 alone. |
| E1 | Static reasoning (complexity, code reading) | "This is O(n^2) in the number of items, so it will dominate at scale." |
| E2 | A single measurement | "One run showed X." Not a result. |
| E3 | Repeated, controlled measurement with spread reported | "Median improved from A to B (spread S), inside/outside noise." |
| E4 | E3 plus an end-to-end or production-like confirmation | "The user-visible metric improved." |

An optimization may be *attempted* on E1 when the complexity gap is large and the change is GREEN, but it is only *kept* on E3 or better.

## 2. Work at the highest level first

Gains shrink and risk grows as you go down this list. Exhaust upper levels before touching lower ones.

1. Eliminate the work (do not compute, fetch, or parse it at all).
2. Better algorithm or better query.
3. Better data structure or data layout.
4. Batching, caching, avoiding round trips.
5. Concurrency or parallelism.
6. Implementation tuning (allocations, copies, hot-loop details).
7. Build, compiler, and runtime configuration.
8. Rewriting in a lower-level language or adding native code (AMBER).

Going from O(n^2) to O(n log n) usually beats any amount of instruction-level tuning.

## 3. Bound the prize before you chase it (Amdahl)

If a region takes fraction `p` of total time, the best possible overall speedup from making it infinitely fast is `1 / (1 - p)`. A function at 4% of runtime cannot give more than about 4% back. Quote this bound in the proposal so effort matches reward.

## 4. Correctness gates the metric

A change that alters results, error behavior, ordering guarantees, precision, security properties, or public contracts is not an optimization. See [validation-rules.md](validation-rules.md).

## 5. One change at a time

Bundle two optimizations and you get one number you cannot attribute. Make, test, measure, and decide each change separately.

## 6. Neutral is a revert

If the result is within noise, the change has not paid for the complexity it adds. Revert it, or improve the measurement and re-test. Never keep a change on the hope that it helps. Record it either way in the [ledger](../templates/performance-ledger.md).

## 7. Simplicity is a cost

Every optimization adds code someone must read and maintain. Prefer the change that is smaller, clearer, and standard for the ecosystem. State the maintenance cost in the proposal.

## 8. Be proportionate

- Do not rewrite working code that meets its requirement.
- Do not optimize cold code.
- Do not profile everything; profile the thing the symptom points at.
- Stop when the budget is met, when the next candidate is below the noise floor, or when the Amdahl bound says the remaining prize is small.

## 9. Honesty about tools and results

- Run tools you claim to have run. Paste or summarize real output.
- If a tool is unavailable, say so and use the best alternative, labeled as such.
- Do not guess numbers. "Not measured" is an acceptable and useful answer.

## 10. Stay inside your tier

GREEN: proceed and report. AMBER: ask first. RED: ask first and get explicit approval. See [risk-classification.md](risk-classification.md).
