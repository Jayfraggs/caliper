# Runtime and Compiler Performance

Use when the cost comes from the language runtime or the build: interpreter overhead, JIT warm-up, garbage collection, compiler optimization level, runtime flags, native extensions, FFI boundaries, or dependency weight. Language specifics are in the [language modules](../languages/python.md).

## 1. Diagnose before tuning flags

Flags and runtime settings are the *last* levers ([operating-principles](../core/operating-principles.md)). First confirm that the runtime or build is the bottleneck:

| Symptom | Check |
|---|---|
| Slow first calls, fast later | Warm-up: JIT compilation, class loading, caches, lazy initialization. Measure cold and warm separately |
| Long pauses, sawtooth latency | GC behavior: pause times, frequency, heap size versus live set |
| Hot loop is pure interpreter overhead | Profile shows time in the interpreter's dispatch rather than in your logic; consider vectorized libraries, compilation, or native code |
| Native code is slower than expected | Build profile: optimization level, debug assertions, missing LTO, generic target CPU |
| Cost at the language boundary | Many small FFI or native-extension calls with data conversion; batch across the boundary |
| Slow startup or large binary | Dependency count, eager initialization, bundle contents, reflection, class scanning |
| Slow builds | Build-time profile: compile units, incremental caching, dependency graph, test parallelism |

## 2. Warm-up and JIT

- JIT runtimes (JVM, V8, .NET, PyPy) start slow, then optimize hot code, and may deoptimize. Benchmarks must include enough warm-up and report steady state; separately report startup time if it matters.
- Use the runtime's benchmark harness (JMH for JVM, BenchmarkDotNet for .NET, tinybench or similar for JS) because they handle warm-up, forks, and dead-code elimination.
- Beware dead-code elimination and constant folding making microbenchmarks meaninglessly fast. Consume results (blackholes, `black_box`, `DoNotOptimize`).

## 3. Garbage collection

- Reduce allocation rate first; it helps every collector.
- Only then consider heap size, collector choice, and pause targets. Collector and heap settings change memory use, throughput, and tail latency together: measure all three.
- Containers: set heap limits consistent with container memory limits; runtimes may default to a share of host memory.
- Changing collector or runtime flags is AMBER ([risk-classification](../core/risk-classification.md)).

## 4. Compiler and build configuration (native languages)

| Lever | Effect | Caution |
|---|---|---|
| Optimization level (`-O2`/`-O3`, Rust `opt-level`) | Faster code, larger binaries, longer builds | Verify tests; `-O3` is not always faster than `-O2` |
| Link-time optimization (LTO) | Cross-module inlining and dead-code removal | Longer builds; larger memory use at build time |
| Profile-guided optimization (PGO) | Layout and inlining informed by real runs | Needs representative profiling workload; pipeline complexity |
| Target CPU (`-march=native`, `target-cpu=native`) | Uses newer instructions | Binary may crash or fail on other machines; portability trade-off |
| Fast-math and relaxed floating point | Faster math | Changes numerical results; AMBER or rejected |
| Panic/exception strategy, bounds checks, sanitizers | Smaller or faster code | Changes behavior or safety; do not remove safety checks for speed without approval |
| Debug symbols and frame pointers | Needed for profiling | Keep for profiling builds |

Always compare **release builds** and say which flags were used. Keep the build configuration under version control so results are reproducible.

## 5. Native extensions and FFI

- Moving a hot path to native code (C, C++, Rust) can pay off but adds build complexity, portability concerns, memory-safety risk, and a maintenance burden: AMBER, and only after algorithmic and library options are exhausted.
- Minimize crossings: pass large buffers once, do the loop on the native side, avoid per-element calls.
- Check for copying at the boundary; use zero-copy interfaces where the ecosystem supports them.

## 6. Dependency overhead

- Measure startup, binary or bundle size, and transitive dependency count before and after adding or replacing a dependency.
- Replacing an important dependency is AMBER. Check license, maintenance, and API compatibility.
- Lazy-load rarely used heavy modules; remove unused dependencies.

## 7. Procedure

1. Identify the runtime or build layer implicated by evidence.
2. Capture the current configuration (flags, versions, environment variables).
3. Change **one** setting at a time; benchmark with enough warm-up; check correctness, memory, and tail latency, not only the mean.
4. Record the exact configuration with the result ([baseline](../templates/baseline.md)).
5. Ask before changing shared or production configuration (RED if production).
