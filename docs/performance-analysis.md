# Performance Analysis

`caliper.analysis` (`src/caliper/analysis/models.py`, `src/caliper/analysis/ranking.py`) converts parsed `ProfileRecord` data (and optional `BenchmarkRun` data) into structured findings wired into `caliper profile` and `caliper report --kind profile`.

## Findings Split

Every finding is linked to its `profile_id` and separated into four sections:

1. **Observed:** objective facts recorded by the profiler (duration, top-function self time, call count, allocation bytes).
2. **Inference:** deterministic ranking attribution derived from the 8-factor score.
3. **Hypothesis:** testable performance explanations (never stated as proven causes).
4. **Recommendation:** concrete next steps (e.g., benchmark an isolated change before keeping).

## 8-Factor Deterministic Ranking

Weights sum to `1.0` (source of truth: `FACTOR_WEIGHTS` in `src/caliper/analysis/ranking.py`):
`self_time_share` (`0.25`), `cumulative_time_share` (`0.15`), `allocation_pressure` (`0.15`), `call_frequency` (`0.10`), `io_wait_involvement` (`0.10`), `benchmark_tail_ratio` (`0.10`), `benchmark_variance_cv` (`0.10`), `allocation_count_pressure` (`0.05`).

See [profile-interpretation.md](profile-interpretation.md) and [regression-detection.md](regression-detection.md).
