# Example: Rust Cloning and Allocation

Scenario: a Rust service function formats and filters records, cloning strings and collecting intermediate vectors. This is a **structure demonstration**: no Rust toolchain was run to produce it, so measurement slots are marked `<measured>` and must be filled from real runs. It applies the [Rust module](../languages/rust.md).

## 1. Inspect and classify

Rust crate with a hot function `render_active(records: &[Record]) -> Vec<String>`. Memory and CPU domains; suspected cause: allocation and copies ([profiling/memory](../profiling/memory.md), [patterns/memory-allocation](../patterns/memory-allocation.md)).

## 2. Baseline (not yet changed)

1. Add a Criterion benchmark with representative record counts, using `black_box` on inputs and outputs. Save a named baseline (for example `before`) from a `--release` build.
2. Profile a release build with line tables (flame graph or `perf`) and, if allocation is suspected, an allocation profiler.
3. Record: `<measured>` time per call, `<measured>` allocations per call, `<measured>` peak memory.

## 3. Original code (oracle)

```rust
fn render_active(records: &[Record]) -> Vec<String> {
    let active: Vec<Record> = records.iter().cloned().filter(|r| r.active).collect();
    active.iter().map(|r| format!("{}:{}", r.name.clone(), r.id)).collect()
}
```

Evidence needed before editing: the profile must show time or allocations concentrated here (E3). Without it the change is an E1 guess and stays a proposal.

## 4. Hypothesis and tier

Cloning every record before filtering allocates a `String` per record even for inactive ones; an extra `clone()` of `name` allocates again; the intermediate `Vec` is an extra allocation. Filtering by reference and formatting directly removes these. Public signature unchanged. Tier: GREEN (local, behavior-preserving, no `unsafe`).

## 5. Change

```rust
fn render_active(records: &[Record]) -> Vec<String> {
    records
        .iter()
        .filter(|r| r.active)
        .map(|r| format!("{}:{}", r.name, r.id))
        .collect()
}
```

Notes: no `unsafe`; no change to the signature (changing a public signature would be RED); `collect` on an iterator with an unknown size may reallocate, so a `with_capacity` variant is a *separate* experiment to measure, not bundled in.

## 6. Validate

- Run the test suite; add a differential test comparing old and new outputs over generated record sets (empty, all inactive, duplicate names, unicode names).
- Confirm output order is identical.

## 7. Benchmark and decide

Run the same Criterion benchmark against the saved baseline; require the reported change to be outside Criterion's noise. Report `<measured>` before/after for time and allocations. If the result is inside the noise band, report **inconclusive**, check the benchmark input size, and otherwise revert.

## 8. What would require approval

- `unsafe` to avoid bounds checks or copies: AMBER at minimum, with a safety invariant and tests.
- Enabling `lto`, `codegen-units = 1`, `panic = "abort"`, or `target-cpu=native`: AMBER (build and semantics changes).
- Swapping the hasher or collection type for an externally visible container: AMBER or RED depending on the API.
