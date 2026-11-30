# Template: Baseline

Record a reproducible reference point before changing anything. Copy this into `perf/baselines/<name>-<date>.md` (or the project's equivalent). Placeholders appear in angle brackets; replace every one with measured or real values, or write "not recorded".

```markdown
# Baseline: <benchmark name>

- Date: <YYYY-MM-DD>
- Commit: <hash> (clean working tree: <yes|no>)
- Recorded by: <person or agent>
- Purpose: <what question this baseline answers; link to requirement or budget>

## What is measured
- Operation: <function, endpoint, job>
- Metric(s): <execution time | p50/p95/p99 | throughput | peak memory | steady-state memory | allocation rate | CPU | GPU | VRAM | disk I/O | network | startup | build time | energy | cost per op>
- Kind: <microbenchmark | component | end-to-end>
- Regime: <cold | warm | steady state>

## Workload
- Input: <dataset name, size, shape, how generated, seed, location or checksum>
- Why representative: <reason>

## Command
<exact command, including flags and environment variables>

## Environment
- Hardware: <CPU model, cores, RAM, GPU and VRAM if used>
- OS and kernel: <version>
- Runtime and toolchain: <language runtime, compiler, versions>
- Build type and flags: <release | debug, optimization flags, LTO, PGO>
- Dependencies pinned: <lockfile reference>
- Controls: <CPU frequency policy, pinning, background load, isolation>

## Method
- Warm-up: <iterations or duration>
- Measured runs: <count>, independent processes: <count>
- Order: <alternating A/B | sequential>

## Results
| Metric | Central value (median) | Spread (state statistic) | Min | Max | n |
|---|---|---|---|---|---|
| <metric> | <value + unit> | <value + unit> | <value> | <value> | <n> |

- Raw samples: <path to file>
- Observed run-to-run noise on this machine: <value>

## Notes and limitations
<anything that could affect comparison: thermal state, shared runner, cold cache, etc.>
```

## Rules

- Never invent values. A baseline with missing fields is acceptable if the gaps are stated.
- A baseline is valid only for comparison under the same environment class. When hardware, runtime, compiler, or dependencies change, record a new baseline from the base commit before comparing.
- Do not overwrite a baseline to make a result look better; add a new dated one and note why.
- See [benchmarks/benchmark-design](../benchmarks/benchmark-design.md).
