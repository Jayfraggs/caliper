# Caliper V2 Build State

- **Current Stage:** P6 complete (ready for P7)
- **Active Branch:** `v2/p6`
- **Last Verified Commit:** pending P6 commit (previous: `b867ccc` on `v2/p5`)
- **Latest Tag / Release:** `2.0.0a1` (at P4)
- **Config Schema Version:** `1.3` (`1.0 -> 1.1 -> 1.2 -> 1.3` migrations registered)

## Environment Facts

- **OS / Arch:** Linux devbox `6.18.65 x86_64`
- **Python:** `3.12.16` (`.venv/bin/python`)
- **Tooling:** `pytest`, `ruff`, `mypy`, `pyyaml`, `pydantic`, `typer` in `.venv/bin/`
- **Not Run:** Windows, macOS, Python 3.11, Python 3.13, GitHub Actions CI

## Completed Stages

- **P0 (`v2/p0`, `0e6b1d9`):** Repository audit, identity rename, V1 doc archival.
- **P1 (`v2/p1`, `09e2543`):** Package scaffold, config `1.0`, `init`/`doctor`, storage, safety.
- **P2 (`v2/p2`, `cb57212`):** Project detection (`caliper inspect`), capability registry (`caliper integrations`).
- **P3 (`v2/p3`, `58dd640`):** Benchmark definitions, sampling plans, R-7 stats, config `1.1`, `BenchmarkStore`, baselines.
- **P4 (`v2/p4`, `5f51196`, `2.0.0a1`):** `BenchmarkExecutor`, adapters, `caliper benchmark` & `caliper baseline` CLI.
- **P5 (`v2/p5`, `b867ccc`):** Profiling engine (`caliper profile`), config `1.2`, `cProfile`/`tracemalloc`/`node-cpuprof` + fixture adapters.
- **P6 (`v2/p6`):**
  - Config `1.3` (`analysis.*`, `regression.*`, `1.2 -> 1.3` migration).
  - `templates/performance-budget.yaml` and `.caliper/budgets.yaml` loader/wildcard resolver (`caliper.regression.budgets`).
  - Seeded two-sample bootstrap confidence interval + 5-verdict decision table (`BLOCKED`, `INCONCLUSIVE`, `FAIL`, `WARNING`, `PASS`) + `warning`/`fail`/`strict` policy exit-code mapping (`caliper.regression.engine`).
  - 8-factor deterministic bottleneck ranking + fact/hypothesis separation (`caliper.analysis.ranking`).
  - `caliper compare` and `caliper regression` CLI commands (`caliper.regression/1` JSON schema).
  - Regression-injection harness (`tests/regression/test_injection_harness.py`) + `docs/regression-detection.md`.
