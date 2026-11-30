# Example: Python Computational Workload

Scenario: a calculation engine counts index pairs `(i, j)` with `i < j` whose values sum to a target. It is slow on large inputs. This example shows the loop from [SKILL.md](../SKILL.md) applied with the [Python module](../languages/python.md).

**About the numbers:** they were produced by actually running the code below in the package author's sandbox (Python 3.12.3, a single shared vCPU, `timeit`, median of 9 runs per size). Shared sandboxes are noisy, and your numbers will differ. The example demonstrates method, not expected speedups.

## 1. Inspect and classify

Pure-Python numeric loop over user-scaled data: CPU domain plus algorithmic complexity ([profiling/cpu](../profiling/cpu.md), [patterns/algorithmic-complexity](../patterns/algorithmic-complexity.md)). Metric: execution time versus input size. No requirement stated, so the agent asks for the target size and "good enough" time, and records the provisional goal "usable at 100k elements".

## 2. Baseline and profile

Original code (kept as the oracle):

```python
def count_pairs_old(values, target):
    n = len(values)
    total = 0
    for i in range(n):
        for j in range(i + 1, n):
            if values[i] + values[j] == target:
                total += 1
    return total
```

Measured growth with doubling input (median of 9 runs):

| n | Median time | Range across runs |
|---|---|---|
| 500 | 3.7 ms | 0.24 ms |
| 1000 | 14.9 ms | 9.5 ms |
| 2000 | 71.6 ms | 39.4 ms |
| 4000 | 238.2 ms | 74.8 ms |

Time grows roughly fourfold per doubling: quadratic behavior (E1 reasoning confirmed by E3-style repeated measurement). `cProfile` shows all time inside the single function, which is expected for a self-contained loop; a call-level profile cannot go deeper here, so the complexity analysis carries the diagnosis. Note the wide ranges: this machine is noisy, so only large differences are trustworthy.

## 3. Hypothesis and tier

Hypothesis: replacing the inner loop with a running count of previously seen values reduces work from O(n^2) to O(n) expected time; the Amdahl bound is the whole runtime (the function is the workload). Tier: GREEN (local, behavior-preserving, verified by oracle).

## 4. Optimize

```python
from collections import Counter

def count_pairs_new(values, target):
    seen = Counter()
    total = 0
    for v in values:
        total += seen[target - v]
        seen[v] += 1
    return total
```

## 5. Validate correctness

Differential test of old versus new on 3,006 cases (edge cases such as empty, single element, equal values, zeros, negatives, plus 3,000 random inputs). Result: **0 mismatches**. Numeric policy: integer arithmetic, exact equality required. If values were floating point, the agent would first define a tolerance and discuss whether exact-match semantics still hold ([core/validation-rules](../core/validation-rules.md)).

## 6. Benchmark and decide

| n | Before (median) | After (median) | Relative change | Ranges before / after |
|---|---|---|---|---|
| 500 | 3.738 ms | 0.116 ms | 96.9% lower | 0.24 / 0.02 ms |
| 1000 | 14.873 ms | 0.241 ms | 98.4% lower | 9.5 / 0.10 ms |
| 2000 | 71.564 ms | 0.603 ms | 99.2% lower | 39.4 / 0.31 ms |
| 4000 | 238.221 ms | 0.991 ms | 99.6% lower | 74.8 / 0.16 ms |

The difference is far larger than the run-to-run range at every size, and the after-side grows about linearly. Verdict: **improved** (repeated measurements, same machine, same inputs; microbenchmark, not end-to-end). The agent notes that it did **not** measure memory (the Counter holds up to n entries) and that a very small input was not tested for regression beyond n = 500; it would add those before merging.

## 7. Record and guard

- Ledger entry: idea, before and after numbers, verdict kept, tier GREEN.
- Keep a focused benchmark at the largest realistic size and track it in CI as a trend ([core/continuous-integration](../core/continuous-integration.md)). Do not add a wall-clock assertion to the test suite: timing assertions on shared machines are flaky. If a hard gate is wanted, use a deterministic metric such as an operation count.
- Keep the old implementation only as a test oracle, not in production code.

## What the agent did **not** do

It did not recommend a native rewrite or a JIT library before fixing the algorithm, did not change numeric types, and did not claim a speedup from one run.
