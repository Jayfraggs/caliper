# Review Checklist

Use at L2 review of a diff, before declaring an optimization done, and when reviewing another agent's or developer's performance change. Answer each item yes, no, or not applicable; "no" needs an action or an explicit note.

## A. Before changing anything

- [ ] Is there a stated metric and target or budget?
- [ ] Is there a reproducible baseline (command, input, environment, raw results)?
- [ ] Does a profile or clear complexity argument show where the cost is?
- [ ] Is the share of the resource owned by this code known, with its Amdahl bound?
- [ ] Is the change at the highest sensible level (work eliminated, algorithm, data structure) before micro-tuning?
- [ ] Is the tier assigned, and has approval been obtained for AMBER and RED?

## B. The change

- [ ] One idea, small, isolated, easy to revert?
- [ ] No unrelated refactors or formatting mixed in?
- [ ] Original behavior preserved, including errors, ordering, and edge cases?
- [ ] No weakened validation, security, timeouts, or reliability mechanisms?
- [ ] New dependencies or native code justified and approved?
- [ ] Concurrency added only where evidence says it helps; shared state and ordering reviewed?
- [ ] Caches: key complete, bounded size, staleness window stated, invalidation defined, isolation between users?
- [ ] Complexity added is explained in a comment and is worth the gain?

## C. Correctness evidence

- [ ] Existing tests passed before and after?
- [ ] Characterization, golden, or differential tests cover the changed behavior?
- [ ] Numeric policy (bitwise or tolerance) stated and verified?
- [ ] Race detector or sanitizer run where relevant?
- [ ] No test was edited, skipped, or deleted to get a pass?

## D. Measurement evidence

- [ ] Same command, input, build type, and environment before and after?
- [ ] Warm-up separated from measurement; cold versus warm stated?
- [ ] Repeated runs, raw results kept, median and spread reported?
- [ ] Improvement exceeds noise, or the result is labeled inconclusive?
- [ ] Microbenchmark result confirmed by an end-to-end measurement where it matters?
- [ ] Absolute and relative change both reported; no cherry-picked run?
- [ ] Memory and other metrics checked for trade-offs (did speed cost memory, tail latency, or startup?)

## E. Closing the loop

- [ ] Ledger updated (kept, reverted, or inconclusive)?
- [ ] Baseline refreshed if the change was kept?
- [ ] A guard exists (benchmark, counter, budget, or alert) so it cannot silently regress?
- [ ] Report lists what is still unproven?

## Red flags

Optimization with no profile; "obvious" wins with no measurement; a speedup that needed a test change; several changes measured as one; cache with no invalidation story; a bigger pool, thread count, or batch size applied without evidence; a benchmark that measures setup instead of the work; a result reported from one run.
