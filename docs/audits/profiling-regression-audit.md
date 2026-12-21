# Profiling and Regression Audit

> Retrospective audit written after implementation of P5–P10 and FX1; it describes the code as it is, not a pre-implementation plan.

## Profiling Engine & Adapters

- `src/caliper/profiling/engine.py` orchestrates profiler execution via `CommandRunner`, preserves original output byte-for-byte with SHA-256 hashes under `.caliper/profiles/raw/<id>/`, and keeps `ProfileRecord` distinct from `BenchmarkRun`.
- Registered adapters (`src/caliper/profiling/adapters/registry.py`): `cprofile`, `tracemalloc`, `py-spy`, `perf`, `cargo-flamegraph`, `samply`, `node-cpuprof`, `generic`.
- Documented-only placeholders (`DEFERRED_PROFILERS`): `jfr`, `go-pprof`, `valgrind`, `nsight`.
- `caliper.analysis.build_analysis_finding` is wired into `caliper profile` output/reports (`src/caliper/cli/profile.py`) and `report --kind profile` (`src/caliper/reporting/generator.py`).

## Regression Engine & Storage Integration

- `src/caliper/regression/engine.py` computes seeded two-sample bootstrap confidence intervals (`percentile_r7`, default `2000` iterations, `seed=42`) on median worsening %.
- Five verdicts: `BLOCKED`, `INCONCLUSIVE`, `FAIL`, `WARNING`, `PASS`. No-budget policy follows D-19 / FX1 T3: worsening with CI excluding `0%` → `WARNING`; improvement or CI including `0%` → `PASS`; never `FAIL` without a budget.
- Every `compare` / `regression` run (unless `--no-save`) persists `.caliper/regressions/<comparison_id>.json`, appends a `regression_comparison` event to `.caliper/history/events.jsonl`, indexes into the optional SQLite `regressions` table, and is validated by `caliper validate`.

## Statistical & Platform Limitations

- Bootstrap assumes i.i.d. samples; shared CI runners introduce correlated jitter (use `warning` policy or dedicated runners).
- Live external profiler binaries (`py-spy`, `perf`, `samply`, `cargo-flamegraph`) are **not** run in standard CI.
- `cprofile` and `tracemalloc` timings are instrumented and never interchangeable with benchmark timings.
