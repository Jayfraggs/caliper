# C and C++

Native code gives full control, and full responsibility: speed comes from algorithms, memory layout, and avoiding hidden costs, and mistakes become undefined behavior. Measure on optimized builds with realistic inputs.

## 1. Common bottlenecks

- Cache misses from pointer-heavy structures (linked lists, `std::map`, `shared_ptr` graphs) and poor data layout.
- Needless copies (passing large objects by value, returning without move semantics, temporaries), `std::string` churn, `std::vector` growth without `reserve`.
- Heap allocation in hot loops; virtual dispatch or type erasure in inner loops; exceptions used for control flow.
- Lock contention, false sharing, atomics in hot paths.
- Unvectorized loops due to aliasing or dependencies; branch mispredictions.
- Under-optimized or debug builds; missing inlining across translation units.

## 2. Profiling tools

| Tool | Use when |
|---|---|
| Linux `perf` (record, report, annotate, stat, c2c) | General CPU profile and hardware counters; build with symbols and frame pointers (`-g -fno-omit-frame-pointer`) or use DWARF unwinding |
| Intel VTune, Instruments (macOS), Visual Studio Profiler | Platform-native deep analysis |
| Valgrind (Callgrind, Cachegrind, Massif) | Deterministic instruction and cache simulation; very slow, so small inputs |
| `heaptrack` | Allocation profiling on Linux |
| Flame graphs from `perf` stacks | Visualizing hot call paths |
| Compiler reports (`-fopt-info-vec`, `-Rpass=loop-vectorize`) | Why a loop was or was not vectorized |
| Compiler Explorer or `objdump -d` | Inspecting generated code |

## 3. Benchmarking tools

Google Benchmark with `benchmark::DoNotOptimize` and `ClobberMemory` to defeat dead-code elimination; Catch2 or doctest benchmark features if already used; `hyperfine` for whole programs. Use the release configuration of the real build system. Pin CPU frequency and affinity for stable results ([benchmarks/benchmark-design](../benchmarks/benchmark-design.md)).

## 4. Optimization opportunities

1. **Algorithm and structure:** replace node-based containers with contiguous ones (`std::vector`, flat maps) when access patterns allow; sort once; reduce passes.
2. **Layout:** struct-of-arrays for hot fields; keep hot data small and contiguous; align and pad to avoid false sharing (`alignas`, cache-line sizes).
3. **Allocation:** `reserve`, reuse buffers, arenas or pool allocators where measured, small-buffer optimization, `string_view` and `span` to avoid copies, move semantics.
4. **Dispatch:** devirtualize hot paths, templates or `final` where appropriate.
5. **Vectorization:** make loops simple and alias-free (`restrict`-style qualifiers, `const`); check the vectorization report; use libraries before intrinsics; runtime CPU dispatch for distributed binaries.
6. **Parallelism:** standard parallel algorithms, thread pools, or task libraries after profiling ([profiling/concurrency](../profiling/concurrency.md)). AMBER.
7. **Build:** `-O2`/`-O3`, link-time optimization, profile-guided optimization. See [profiling/runtime-compiler](../profiling/runtime-compiler.md). AMBER.

## 5. Runtime and build considerations

- `-march=native` and similar flags produce binaries that may not run on other CPUs; AMBER.
- `-ffast-math` changes floating-point semantics; AMBER and usually rejected without an explicit tolerance policy.
- Sanitizers (AddressSanitizer, UndefinedBehaviorSanitizer, ThreadSanitizer) are for correctness runs; do not time with them.
- Link and library choices (allocator replacement, static versus dynamic linking) affect speed and deployment.

## 6. Common mistakes

- Benchmarking `-O0` or debug builds; benchmarks the compiler optimizes away.
- Hand-written intrinsics before checking the compiler or a library already does it.
- Introducing undefined behavior (strict aliasing, out-of-bounds, signed overflow, data races) that "works" until the next compiler update.
- Premature `inline`, `constexpr`, or template cleverness that bloats code size and hurts instruction-cache behavior.
- Using `-march=native` binaries on heterogeneous fleets.

## 7. Correctness and safety

Memory safety is the main risk: validate with sanitizers and tests after every change. Do not remove bounds checks or error handling for speed without approval. Floating-point reassociation and vectorization can alter results ([validation-rules](../core/validation-rules.md)). Threading changes require race analysis.

## 8. Example workflow

1. Release build with symbols; Google Benchmark baseline for the function; save results.
2. `perf record` and `perf stat` to see if it is memory-bound, branchy, or simply doing too much work.
3. Fix the highest-level cause (algorithm, container choice, copies), keeping the old version as the oracle.
4. Run tests plus sanitizer builds; differential-test old versus new.
5. Re-run the benchmark on the release build; report counters and time; record in the ledger.
