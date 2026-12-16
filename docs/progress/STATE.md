# Caliper V2 Build State

- **Current Stage:** P7 complete (ready for P8)
- **Active Branch:** `v2/p7`
- **Last Verified Commit:** pending P7 commit (previous: `6459051` on `v2/p6`)
- **Latest Tag / Release:** `2.0.0a1` (at P4)
- **Config Schema Version:** `1.4` (`1.0 -> 1.1 -> 1.2 -> 1.3 -> 1.4` migrations registered)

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
- **P6 (`v2/p6`, `6459051`):** Regression engine (`caliper compare`, `caliper regression`), budgets, 8-factor analysis ranking, config `1.3`.
- **P7 (`v2/p7`):**
  - Config `1.4` (`optimisation.*`, `1.3 -> 1.4` migration).
  - Enforceable 15-state experiment lifecycle (`caliper.experiments.state_machine`) with atomic persistence & crash-resume (`ExperimentStore`).
  - Hard gates 1–5 enforced in code (baseline required, correctness before candidate, `keep` gate, AMBER/RED approval gate, definition fingerprint lock).
  - `change_type` + diff-based risk escalation (`GREEN`/`AMBER`/`RED`), `SafetyPolicy` approval checkpoints, read-only Git capture + non-Git SHA-256/`recovery_plan` fallback, history awareness (`find_prior_failures`).
  - `caliper optimise` CLI (`caliper.optimise/1`) + `docs/optimisation.md` + full real-component acceptance workflow.
