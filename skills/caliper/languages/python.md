# Python

Applies to CPython unless noted. Python is often fast enough when the heavy lifting runs in optimized native libraries; slowness usually comes from algorithms, Python-level loops over large data, repeated work, or I/O. **Consider algorithmic and library-level improvements before recommending a native rewrite.**

## 1. Common bottlenecks

- Python-level loops over large arrays or rows that a vectorized library call would handle.
- Quadratic patterns: `x in list` inside loops, repeated string concatenation, repeated sorting, nested loops over the same data.
- Repeated parsing, regex compilation, or I/O in loops; per-item function-call overhead.
- Excess object creation and attribute lookups in hot loops; huge temporary lists.
- Pandas row-wise `apply`, repeated `concat`, chained copies.
- I/O-bound code run synchronously; CPU-bound code stuck behind the global interpreter lock when threaded.

## 2. Profiling tools (what and when)

| Tool | Use when |
|---|---|
| `cProfile` + `pstats` (standard library) | First look at where time goes by function; deterministic, so overhead is higher |
| `py-spy` (`record`, `top`, `dump`) | Sampling a running process with low overhead, no code change; can need ptrace permission; use `--native` to see native frames |
| `pyinstrument` | Readable sampling call trees |
| `line_profiler` (`kernprof -l`) | Line-level time inside a function already identified as hot |
| Scalene | CPU, memory, and copy volume per line, including native time |
| Memray / `tracemalloc` | Allocation hot spots and leaks ([profiling/memory](../profiling/memory.md)) |

## 3. Benchmarking tools

`timeit` for tiny snippets; `pytest-benchmark` inside test suites (save and compare runs); `pyperf` for rigorous microbenchmarks with multiple processes and statistics; `hyperfine` for whole-program command timing. Separate warm-up and use representative data sizes. See [benchmarks](../benchmarks/benchmark-design.md).

## 4. Optimization opportunities (highest level first)

1. **Algorithm and data structure:** sets and dicts for membership and lookups, `collections.deque`, `heapq`, `bisect`, sorting once with `key`, avoiding repeated recomputation.
2. **Vectorize** numeric work with array libraries (NumPy, Polars, etc.) instead of Python loops; avoid per-element Python calls.
3. **Reduce work:** `functools.lru_cache` or manual memoization for pure functions (bounded size), precompile regexes, hoist invariants, stream with generators instead of building lists.
4. **Batch I/O:** fewer, larger reads, writes, and queries; `str.join` for building strings.
5. **Concurrency by workload:** `asyncio` or threads for I/O-bound; `multiprocessing` or `concurrent.futures.ProcessPoolExecutor` for CPU-bound (watch serialization and startup costs). AMBER architecture change.
6. **Accelerate hot kernels** only after the above: Numba (JIT for numeric code), Cython, mypyc, or a native extension (for example Rust via PyO3). AMBER: new dependency, build complexity, and possible numeric differences.
7. `__slots__` and fewer small objects for memory-heavy data; compact arrays (`array`, NumPy dtypes) over lists of Python numbers.

## 5. Runtime-specific considerations

- The global interpreter lock limits CPU parallelism across threads in standard builds. Free-threaded builds exist in recent versions; check the current Python documentation for support status before relying on them.
- Recent CPython versions include interpreter speedups; an upgrade can help but is a runtime change (AMBER) and needs the full test suite.
- Import time can dominate CLI startup: measure with `python -X importtime`.
- Native libraries may use multiple threads internally; avoid oversubscription when combining them with your own pools.

## 6. Common mistakes

- Optimizing before profiling; micro-tuning code that is 2% of runtime.
- Adding `lru_cache` to impure functions or with unbounded growth on large key spaces.
- Using multiprocessing for small tasks where serialization dominates.
- Measuring with tiny inputs or in a debugger or profiler-enabled run.
- Rewriting in native code when an algorithm change would give more.

## 7. Correctness and safety

- Floating-point: vectorized and parallel reductions can change summation order. Define tolerance and verify with explicit tolerance comparisons (for example `numpy.testing.assert_allclose`); use `math.fsum` or higher-precision types where exactness matters. See [validation-rules](../core/validation-rules.md).
- Memoization requires pure, hashable inputs; mutable arguments and hidden state break it.
- Generators are single-use and lazy: changing eager lists to generators changes behavior if consumed twice or if side effects are expected.
- Dtype changes (float64 to float32, int64 to int32) alter results and overflow behavior: AMBER.

## 8. Example workflow (compact)

1. Baseline with `pytest-benchmark` or `hyperfine` on a representative input; save raw results.
2. `py-spy record` or `cProfile` to find the dominant function; confirm with `line_profiler`.
3. Identify the cause (for example a nested loop, a list membership test, repeated parsing).
4. Fix at the highest level that applies (algorithm or vectorization) and keep the old function as a test oracle.
5. Differential test old versus new on generated inputs with the agreed numeric tolerance.
6. Re-run the benchmark; report median and spread, memory if relevant; record in the ledger.

A worked example is in [examples/python-example](../examples/python-example.md).
