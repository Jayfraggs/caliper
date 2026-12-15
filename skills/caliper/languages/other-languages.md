# Other Languages: Generic Fallback Workflow

For languages without a dedicated module (Ruby, PHP, Swift, Kotlin on Android, Scala, Haskell, Elixir, R, Julia, MATLAB, Lua, shell, SQL-heavy code, and so on), follow this workflow and adapt it using the language's official documentation.

## 1. Find the tools

Search for the language's own performance tooling, in this order:

1. **Built-in or standard-library profiler and timer** (most ecosystems ship one).
2. **Community-standard sampling profiler** for the runtime (look for flame-graph support).
3. **Benchmark harness**: a statistics-aware framework, not a manual loop. Look for its warm-up, repetition, and result-comparison features.
4. **Platform tools** that work on any native process: Linux `perf`, Instruments, Windows tools ([profiling/cpu](../profiling/cpu.md)).
5. **Memory profiler or heap-dump tool** for the runtime ([profiling/memory](../profiling/memory.md)).

If you cannot identify a tool with confidence, say so and propose the least invasive measurement available (wall-clock timers around the operation with repeated runs and warm-up). Do not invent tool names, flags, or output.

## 2. Characterize the runtime

Answer these from the documentation; they decide where costs hide.

| Question | Why it matters |
|---|---|
| Compiled ahead of time, JIT, or interpreted? | Warm-up, startup, and what a benchmark must discount |
| Garbage collected, reference counted, or manual? | Allocation cost, pause behavior, leak types |
| Threading model: true parallel threads, a global lock, green threads, actors? | What concurrency can achieve |
| Native-code escape hatch available? | Options for hot kernels (AMBER) |
| Numeric types and precision defaults | Correctness under optimization |
| Standard idioms for vectorized or bulk operations | The usual route to big speedups in high-level languages |

## 3. Apply the universal loop

1. Baseline with the harness on representative input.
2. Profile with a sampling profiler; find the dominant function or query.
3. Fix at the highest level: algorithm, data structure, bulk or vectorized operation, fewer round trips, caching ([patterns](../patterns/algorithmic-complexity.md)).
4. Test correctness with a differential oracle ([validation-rules](../core/validation-rules.md)).
5. Re-measure under the same conditions; report median and spread; record the result.

## 4. Generic bottlenecks that recur everywhere

Quadratic loops; repeated parsing or compilation of the same thing; per-item I/O or queries; string building by repeated concatenation; excessive allocation; synchronous waiting on slow dependencies; missing caching of pure expensive results; serialization cost; startup cost from eager initialization.

## 5. Ecosystem notes (verify against current docs)

- Dynamic languages usually gain most from bulk or vectorized library calls, database-side work, and caching.
- Mobile languages (Swift, Kotlin) use platform profilers; see [profiling/system-level](../profiling/system-level.md).
- Database-heavy code: [profiling/database](../profiling/database.md).
- R, Julia, and MATLAB: vectorization and avoiding copies matter; use their built-in profilers and benchmarking packages.
- Shell scripts: avoid spawning processes in loops; use built-ins and pipelines; time with `hyperfine`.

## 6. Safety

The tier rules are identical in every language ([risk-classification](../core/risk-classification.md)). If you are not confident in the semantics of an optimization in an unfamiliar language, treat it as AMBER and ask.

## 7. Contributing a dedicated module

If a language deserves its own module, follow [CONTRIBUTING](../../../CONTRIBUTING.md): cover bottlenecks, profiling tools, benchmarking tools, optimization opportunities, runtime considerations, common mistakes, correctness concerns, and an example workflow.
