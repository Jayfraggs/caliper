# Caliper V2 Build State

- **Current Stage:** P8 complete (`2.0.0b1` Beta candidate; ready for P9)
- **Active Branch:** `v2/p8`
- **Last Verified Commit:** pending P8 commit (previous: `ebce91a` on `v2/p7`)
- **Latest Version:** `2.0.0b1` (wheel built and smoke-tested; not tagged or pushed)
- **Config Schema Version:** `1.5` (`1.0 -> 1.1 -> 1.2 -> 1.3 -> 1.4 -> 1.5` migrations registered)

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
- **P7 (`v2/p7`, `ebce91a`):** Guided optimisation engine (`caliper optimise`), 15-state machine, hard gates 1–5, risk/approvals, config `1.4`.
- **P8 (`v2/p8`):**
  - Config `1.5` (`storage.sqlite_index`, `storage.retention.*`, `reporting.*`, `1.4 -> 1.5` migration).
  - Canonical history queries (`runs`, `baselines`, `experiments`, `profiles`, `events`, `env-diff`, `trends` with intervals & sparklines) in `caliper.history.queries`.
  - Explicit policy-gated retention (`caliper history prune`, dry-run by default; protected categories untouchable) in `caliper.history.retention`.
  - Optional, rebuildable SQLite index (`caliper history reindex`, parity-tested, resilient to corruption) in `caliper.history.sqlite_index`.
  - Deterministic Markdown/JSON reports with verifiable evidence links and atomic `.caliper/reports/index.json` (`caliper report`).
  - Complete `caliper validate` checks + `docs/storage.md` + `2.0.0b1` wheel build and clean-venv smoke test.
