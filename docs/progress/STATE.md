# Caliper build state

## Stages

| Stage | Status | Branch | Last commit | Report |
|---|---|---|---|---|
| P0 audit, rename, restructure | complete | `v2/p0` | `0e6b1d9` | [P0-report.md](reports/P0-report.md) |
| P1 toolkit foundation | complete | `v2/p1` | `09e2543` | [P1-report.md](reports/P1-report.md) |
| P2 project intelligence | complete | `v2/p2` | `cb57212` | [P2-report.md](reports/P2-report.md) |
| P3 benchmark core | complete | `v2/p3` | `58dd640` | [P3-report.md](reports/P3-report.md) |
| P4 runner, adapters, CLI (`2.0.0a1`) | complete | `v2/p4` | `5f51196` | [P4-report.md](reports/P4-report.md) |
| P5 profiling engine | complete | `v2/p5` | (pending final commit) | [P5-report.md](reports/P5-report.md) |
| P6 analysis and regression | not started | `v2/p6` | | |
| P7 guided optimisation | not started | `v2/p7` | | |
| P8 history and reporting | not started | `v2/p8` | | |
| P9 skill and agent adapters | not started | `v2/p9` | | |
| P10 hardening and release | not started | `v2/p10` | | |

## Current stage detail

- **Doing now:** P5 complete; ready for P6 (`v2/p6`).
- **Done in this stage (task IDs):** T1–T5.
- **Next:** Start P6 on `v2/p6`.
- **Blockers / questions for the user:** None.

## Environment facts

- **Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (`main`)
- **OS / architecture:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **Python versions available:** Python `3.12.16` (tested); Python `3.11` and `3.13` not installed (**NOT RUN**).
- **Profilers:** `cProfile`, `tracemalloc`, `node-cpuprof` (`node v22.23.5`) available & verified; `py-spy`, `perf`, `cargo-flamegraph`, `samply` absent (`perf_event_paranoid=2`).

## Deviations from the prompts or `docs/decisions.md`

- `profiling.preserve_original_output` accepts only `True` (`Literal[True] = True`) so raw profiler outputs are never discarded.

## Known gaps carried forward

- `py-spy` and `perf` are **fixture-tested, real tool NOT RUN**; `cargo-flamegraph` and `samply` are **documented, real tool NOT RUN**.
- `criterion` and `benchmarkjs` benchmark adapters are **fixture-tested, real tool NOT RUN**.
- Windows and macOS are **unverified**; Python `3.11`/`3.13` and GitHub Actions CI **NOT RUN**.
- Agent adapters (`skills/caliper/adapters/*`) are **Documented** only (scheduled for P9).
