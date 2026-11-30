# Optimization Workflow

Turns profiling findings into kept, measured improvements. Follows steps 5 to 11 of the loop in [SKILL.md](../SKILL.md).

## 1. Prioritize candidates

Rank every candidate; do not just take the biggest. Score each on five questions, qualitatively (high/medium/low), and write the reasoning:

| Question | Source |
|---|---|
| Expected impact: what share of the resource does it own, and what share can the change remove? | Profile, Amdahl bound |
| Confidence: is the evidence repeated and consistent? | [Evidence ladder](operating-principles.md) |
| Effort: how much code changes? | Estimate |
| Risk: could behavior, precision, security, or APIs change? Which tier? | [risk-classification](risk-classification.md) |
| Maintenance cost: does it make the code harder to read or test? | Judgment |

Start with high impact, high confidence, low risk, low effort. Move to riskier items only if the budget is still unmet.

## 2. Write the hypothesis

Before editing, state in two or three lines (use [optimization-proposal](../templates/optimization-proposal.md) for anything beyond trivial):

- What is slow and the evidence.
- Why the change should help (mechanism, not hope).
- Which metric should move, by roughly how much, and what would falsify the hypothesis.
- The tier, and the approval needed if AMBER or RED.

## 3. Choose the lever (highest level first)

Follow the order in [operating-principles](operating-principles.md): eliminate work, algorithm, data structure/layout, batching and caching, concurrency, implementation tuning, build/runtime flags, lower-level rewrite. Use the matching pattern module for fixes: [algorithmic-complexity](../patterns/algorithmic-complexity.md), [data-structures](../patterns/data-structures.md), [memory-allocation](../patterns/memory-allocation.md), [caching](../patterns/caching.md), [parallelism](../patterns/parallelism.md), [database-optimization](../patterns/database-optimization.md), [data-processing](../patterns/data-processing.md).

## 4. Make the change

- **Small and isolated.** One idea per change; one commit per idea where the project uses commits.
- **Reversible.** Keep the diff easy to revert. Do not mix in refactors, formatting, or unrelated fixes.
- **Preserve the original** until the new version has proven itself (keep it behind a test oracle or in version control; for risky rewrites keep the old function for differential testing).
- **Comment the why.** Explain non-obvious optimizations and the invariant they rely on, and link the ledger entry.
- **Stay in tier.** If the change turns out to need an AMBER or RED action, stop and ask.

## 5. Test

Run the project's full relevant test suite plus the checks in [validation-rules](validation-rules.md). A red test after an "improvement" means revert or fix, never loosen the test.

## 6. Benchmark

Use the same command, input, build type, and environment as the baseline. Alternate old and new runs where you can. Report median and spread. Follow [statistical-validity](../benchmarks/statistical-validity.md).

## 7. Decide

| Result | Action |
|---|---|
| Clear improvement beyond noise, correctness evidence intact, complexity acceptable | **Keep.** Record numbers. |
| Direction is good but gain is small relative to added complexity | **Revise** toward something simpler, or revert. |
| Within noise | **Inconclusive.** Do not claim success. Improve the measurement (more runs, better isolation, bigger input, deterministic counters) or revert. |
| Worse | **Revert.** |
| Faster but a test failed or behavior changed | **Reject.** See the rejection protocol in [validation-rules](validation-rules.md). |

"It should help" is not a reason to keep a change that did not measurably help.

## 8. Record

Append to the project ledger ([performance-ledger](../templates/performance-ledger.md)) for every attempt, including reverted and inconclusive ones, so dead ideas are not retried. Update the baseline if the change is kept ([baseline](../templates/baseline.md)).

## 9. Re-profile and repeat or stop

After a kept change the profile shifts. Re-profile before choosing the next candidate. Stop when:

- the target or budget is met;
- the next candidate's Amdahl bound is below the noise floor;
- remaining options are AMBER or RED and not approved; or
- the user said enough.

## 10. Guard

Add or confirm a guard for the metric you improved: a focused benchmark, a deterministic counter assertion, a budget check, or monitoring. See [continuous-integration](continuous-integration.md) and [benchmarks/regression-detection](../benchmarks/regression-detection.md).
