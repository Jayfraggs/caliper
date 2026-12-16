# Stage P6 Report — Analysis and Regression Engine

## 1. Summary

Stage P6 implements the statistical regression detection engine, `.caliper/budgets.yaml` budget loader/resolver, transparent 8-factor deterministic bottleneck ranking, `caliper compare` / `caliper regression` CLI commands, config `1.3` (`analysis.*`, `regression.*`), and a synthetic + real-timing regression-injection harness.

## 2. Deliverables Implemented

- **Config `1.3` (`src/caliper/config/`):** Added `AnalysisConfig` (`confidence_level=0.95`, `minimum_samples=20`, `flag_high_variance=True`) and `RegressionConfig` (`default_policy="warning"`, `compare_environment=True`, `require_correctness_tests=True`) with `_migrate_1_2_to_1_3`.
- **Budgets (`templates/performance-budget.yaml`, `src/caliper/regression/budgets.py`, `models.py`):** Pydantic-validated `.caliper/budgets.yaml` loader supporting both `warning_pct`/`failure_pct`/`min_samples` and template aliases (`warning_threshold_percent`/`failure_threshold_percent`/`minimum_samples`), `warning_pct <= failure_pct` validation, and exact-before-wildcard `resolve_budget`.
- **Regression Engine (`src/caliper/regression/engine.py`):**
  - Seeded two-sample bootstrap confidence interval (`random.Random(seed)` + `percentile_r7`).
  - 5-verdict decision table (`BLOCKED`, `INCONCLUSIVE`, `FAIL`, `WARNING`, `PASS`).
  - Invariants enforced: never `FAIL` without a budget; never `FAIL` when environment comparability is `different` or `unknown`.
  - Policy exit-code mapping: `warning` (`0`/`7`), `fail` (`0`/`4`/`7`), `strict` (`0`/`4`/`6`/`7`).
- **Bottleneck Analysis (`src/caliper/analysis/`):** `AnalysisFinding` separating `observed_facts` from `hypotheses`, plus deterministic 8-factor ranking (`self_time_share`, `cumulative_time_share`, `call_frequency`, `allocation_pressure`, `allocation_count_pressure`, `io_wait_involvement`, `benchmark_tail_ratio`, `benchmark_variance_cv`).
- **CLI (`src/caliper/cli/regression.py`):** `caliper compare --baseline ... --candidate ...` (accepts run IDs or `base-*` baseline IDs) and `caliper regression` (never runs benchmarks unless `--run` is passed), emitting `caliper.regression/1` JSON.
- **Docs:** Created `docs/regression-detection.md`; updated `docs/configuration.md`, `docs/cli-reference.md`, `docs/schemas.md`, `README.md`, and `CHANGELOG.md`.

## 3. Verification Results

All checks ran on Linux `6.18.65 x86_64`, Python `3.12.16`:

- `.venv/bin/ruff check .`: **passed** (0 errors)
- `.venv/bin/ruff format --check .`: **passed** (90 files formatted)
- `.venv/bin/mypy --strict src`: **passed** (0 errors across 76 source files)
- `.venv/bin/pytest -q`: **94 passed** in 39.83s (including `tests/test_regression_and_analysis_p6.py` and `tests/regression/test_injection_harness.py` with `@pytest.mark.slow` real busy-loop timing)
- `python3 scripts/check_repo_docs.py`: **4/4 checks passed** (37 Markdown files)
- `python3 scripts/check_identity.py`: **passed** (0 forbidden hits, 1 existing warning in `SOURCES-AND-INTEGRATION.md`)
- **Not Run:** Windows, macOS, Python 3.11, Python 3.13, GitHub Actions CI.

## 4. V1 Skill Discrepancies Noted for P9

Per P6 scope, V1 skill files were not rewritten here. The following discrepancies should be addressed in P9 when integrating V2 CLI workflows into `skills/caliper/`:

1. `skills/caliper/benchmarks/regression-detection.md`:
   - References `../templates/baseline.md` and `../templates/regression-report.md` (manual Markdown templates) instead of `.caliper/baselines/` and `caliper compare` / `caliper regression --json`.
   - Does not document the 5-verdict decision table (`BLOCKED`, `INCONCLUSIVE`, `FAIL`, `WARNING`, `PASS`) or the `warning`/`fail`/`strict` exit-code policies.
2. `skills/caliper/benchmarks/performance-budgets.md`:
   - Stores budgets in `perf/budgets.md` as freeform Markdown bullets instead of `.caliper/budgets.yaml` (`templates/performance-budget.yaml`) validated by `caliper.regression.budgets`.
