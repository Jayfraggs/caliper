# Benchmark Design

A benchmark is an experiment. A bad design produces confident wrong answers. Design first, run second.

## 1. Define the question and the metric

State: what operation, which metric (execution time, p50/p95/p99 latency, throughput, peak or steady-state memory, allocation rate, CPU utilization, GPU utilization, VRAM, disk I/O, network overhead, startup time, build time, energy, cost per operation), and why it matters to the user or requirement. One benchmark, one question.

## 2. Microbenchmark versus end-to-end

| Kind | Good for | Risk |
|---|---|---|
| Microbenchmark (one function, one loop) | Isolating a change; fast feedback; regression guard for a hot path | Measures an artificial situation: warm caches, dead-code elimination, unrealistic inputs |
| Component benchmark | A module with its real dependencies stubbed | Stubs may hide costs |
| End-to-end benchmark | What users feel; interactions between layers | Slower, noisier, harder to attribute |

Use microbenchmarks to iterate and end-to-end to confirm that the win matters. Report which one a number comes from; never present a microbenchmark gain as an application-level gain.

## 3. Rules (and why)

1. **Representative workload.** Same shape, size, and distribution as real use. A sorted tiny input proves nothing about a sort. Document how the input was generated and why it represents reality.
2. **Equivalent inputs.** The same dataset, fixed seeds, versioned fixtures, for old and new. Different inputs make comparisons meaningless.
3. **Control the environment.** Same machine, build type, toolchain, flags, and runtime versions. Record them. On Linux consider a fixed CPU frequency governor (not on shared systems without approval), pinning to cores, disabling unrelated background work, and noting turbo and thermal throttling.
4. **Separate warm-up from measurement.** Discard iterations needed for JIT, caches, pools, and lazy init. Report cold-start separately if it matters.
5. **Repeat.** Many iterations and several independent processes/runs. A single run is an anecdote.
6. **Record raw results** (every sample), not just summary statistics, plus the exact command and commit.
7. **Account for noise.** Measure run-to-run variation (see [statistical-validity](statistical-validity.md)); a change smaller than the noise is not a result.
8. **Interleave A and B.** Alternate old and new (ABAB...) rather than running all A then all B, to cancel drift from heat, caches, and neighbors.
9. **Defeat the optimizer.** Consume results (`black_box`, `Blackhole`, `DoNotOptimize`, or using the value) so the compiler or JIT cannot delete or constant-fold the work. Check generated code if a number looks too good.
10. **Measure the work, not the harness.** Keep setup, I/O, logging, and allocation of test data out of the timed region unless they are the target.
11. **Avoid cherry-picking.** Report the median and spread across all kept runs; never the best run. If you discard runs, state the rule beforehand (for example, documented outlier handling), not after seeing the data.
12. **No improvement claim without evidence.**

## 4. Cold versus warm

Decide which regime you target and say it. "Cold cache" (first request, empty page cache, fresh process) and "warm cache" can differ by orders of magnitude. For cold measurements, reset state between runs deliberately (for example a preparation command before each run in the benchmark runner, restart the process, flush caches where permitted). Do not drop OS caches on shared or production machines.

## 5. Choosing tools

Use the project's existing harness first. Otherwise, by ecosystem: `hyperfine` for whole commands; `pytest-benchmark` and `pyperf` (Python); Criterion.rs or Divan (Rust); Google Benchmark (C++); JMH (Java); BenchmarkDotNet (C#); `go test -bench` with benchstat (Go); `tinybench` or `mitata` (JS); `k6`, Locust, or `autocannon` for services ([load-testing](load-testing.md)).

## 6. Procedure

1. Write the benchmark so it fails loudly if results are wrong (assert correctness of outputs in a separate, untimed check).
2. Run it several times to learn its own variance before changing any code.
3. Record the baseline ([baseline](../templates/baseline.md)): command, commit, environment, raw samples, summary.
4. After the change, run the same benchmark the same way, interleaved with the baseline build if feasible.
5. Compare following [statistical-validity](statistical-validity.md); record using [benchmark-results](../templates/benchmark-results.md).

## 7. Smells

Results that are suspiciously fast (optimizer deleted the work); huge variance; times that scale with nothing; "improvement" that disappears when run in another order; a benchmark whose input differs between base and head; a microbenchmark that never touches the hot path of the real program.
