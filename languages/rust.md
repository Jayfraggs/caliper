# Rust

Rust gives control over allocation and layout without a garbage collector. Common wins come from avoiding clones and allocations, choosing better data structures, and building correctly. Never trade safety for speed without approval.

## 1. Common bottlenecks

- Unnecessary `clone()`, `to_string()`, `to_vec()`, `collect()` into intermediates, and repeated `String` building.
- Allocation in hot loops (`Vec::new` per iteration, `Box` per element, `format!` in a loop).
- Poor data layout and cache behavior (pointer-heavy structures, `Vec<Vec<T>>` where flat storage fits).
- Lock contention (`Mutex` around hot shared state), excessive atomics, channel overhead.
- Bounds checks in tight loops, dynamic dispatch (`dyn Trait`) where static dispatch fits, missing inlining across crates.
- Debug builds mistaken for real performance.

## 2. Profiling tools

| Tool | Use when |
|---|---|
| `perf` (Linux) with release builds that keep debug info | Sampling profile and hardware counters ([profiling/cpu](../profiling/cpu.md)) |
| `cargo flamegraph` / `samply` | Quick flame graph or sampling UI from a release build |
| `heaptrack`, `dhat`, Valgrind Massif | Allocation sites and peak heap ([profiling/memory](../profiling/memory.md)) |
| `cargo-show-asm` or compiler explorer | Check what the optimizer produced for a hot function |
| `tokio-console` | Diagnosing async runtime tasks (if the project uses Tokio) |

Enable symbols for profiling in the release profile (for example line tables) without changing optimization settings.

## 3. Benchmarking tools

Criterion.rs (statistical micro-benchmarks, saved baselines, comparisons) or Divan; `std::hint::black_box` to stop the optimizer deleting the work; `hyperfine` for whole binaries. Run benchmarks with `cargo bench` (release profile). Save a named baseline before changing code and compare after.

## 4. Optimization opportunities

1. **Borrow instead of clone:** take `&str`, `&[T]`, `&T`; return references or iterators; use `Cow` when ownership is conditional.
2. **Avoid intermediate collections:** chain iterators and `collect` once; use `extend`, `with_capacity`, and `reserve`.
3. **Reuse buffers:** hoist allocations out of loops, `clear()` and reuse `Vec` and `String`; consider arenas or `SmallVec`-style structures when measured.
4. **Better structures:** flat arrays, struct-of-arrays for hot fields, `HashMap` versus `BTreeMap` versus sorted `Vec` by access pattern, faster hashers (an AMBER dependency choice, with HashDoS implications for untrusted keys).
5. **Parallelism:** data-parallel iteration libraries (such as Rayon) for CPU-bound loops; measure scaling ([profiling/concurrency](../profiling/concurrency.md)). AMBER.
6. **Build configuration:** `opt-level`, `lto`, `codegen-units`, `panic` strategy, and `target-cpu`. See section 5.

## 5. Runtime and build considerations

- Always benchmark `--release`. Compare release builds with identical flags.
- `lto` and `codegen-units = 1` can improve speed at the cost of build time. `panic = "abort"` changes unwinding semantics and `target-cpu=native` makes binaries non-portable: both are AMBER.
- Async code: blocking calls inside async tasks stall the executor; use the runtime's blocking pool or async I/O. Task spawning has overhead; do not spawn per tiny item.

## 6. Common mistakes

- Cloning "to satisfy the borrow checker" in a hot path instead of restructuring ownership.
- Reaching for `unsafe` to remove bounds checks or copies without measurement. Avoid `unsafe` unless profiling justifies it *and* the user approves (AMBER at minimum), with a documented safety invariant and tests, including Miri or sanitizers where applicable.
- Benchmarking code the optimizer can delete or constant-fold.
- Using a faster hasher on attacker-controlled keys.
- Measuring debug builds.

## 7. Correctness and safety

Floating-point reassociation (parallel reductions, SIMD) can change results: see [validation-rules](../core/validation-rules.md). Integer overflow behavior differs between debug and release by default; check assumptions. Ordering of `HashMap` iteration is not stable; do not depend on it when swapping structures. Concurrency changes need race review even though the type system prevents data races, since logical races and deadlocks remain.

## 8. Example workflow

1. Criterion baseline for the hot function; save it as a named baseline.
2. Flamegraph or `perf` on a release build to confirm it is hot.
3. Heap profile to count allocations in the path.
4. Replace clones with borrows or reuse buffers; keep types and public signatures unchanged (a signature change is a public API change: RED if public).
5. Run the test suite; add a differential test against the old implementation.
6. Re-run Criterion against the saved baseline; require the improvement to be outside Criterion's reported noise; record it.

A worked example is in [examples/rust-example](../examples/rust-example.md).
