# Caliper build state

## Stages

| Stage | Status | Branch | Last commit | Report |
|---|---|---|---|---|
| P0 audit, rename, restructure | complete | `v2/p0` | `0e6b1d9` | [P0-report.md](reports/P0-report.md) |
| P1 toolkit foundation | complete | `v2/p1` | `09e2543` | [P1-report.md](reports/P1-report.md) |
| P2 project intelligence | complete | `v2/p2` | `cb57212` | [P2-report.md](reports/P2-report.md) |
| P3 benchmark core | complete | `v2/p3` | `58dd640` | [P3-report.md](reports/P3-report.md) |
| P4 runner, adapters, CLI (`2.0.0a1`) | complete | `v2/p4` | (pending final commit) | [P4-report.md](reports/P4-report.md) |
| P5 profiling engine | not started | `v2/p5` | | |
| P6 analysis and regression | not started | `v2/p6` | | |
| P7 guided optimisation | not started | `v2/p7` | | |
| P8 history and reporting | not started | `v2/p8` | | |
| P9 skill and agent adapters | not started | `v2/p9` | | |
| P10 hardening and release | not started | `v2/p10` | | |

## Current stage detail

- **Doing now:** P4 (`2.0.0a1` Alpha) complete; ready for user push/CI and `STAGE-REVIEW.md` before P5.
- **Done in this stage (task IDs):** T1–T7.
- **Next:** Push `v2/p4`, report Windows/macOS CI results, tag `v2.0.0a1` yourself, run `reusable/STAGE-REVIEW.md`, then start P5 on `v2/p5`.
- **Blockers / questions for the user:** None.

## Environment facts

- **Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (`main`)
- **OS / architecture:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **Python versions available:** Python `3.12.16` (tested); Python `3.11` and `3.13` not installed (**NOT RUN**).
- **Tools available:** `git`, `node v22.23.5`, `rustc 1.100.0`, `cargo 1.100.0`, `pytest-benchmark 5.3.1`, `pyperf 2.11.0`, `go`, `java`, `dotnet`, `gcc`, `clang`, `uv`, `pytest`, `ruff`, `mypy`; `py-spy` and `perf` absent.

## Deviations from the prompts or `docs/decisions.md`

- None in P4.

## Known gaps carried forward

- `criterion` and `benchmarkjs` adapters are **fixture-tested, real tool NOT RUN**.
- Windows and macOS are **unverified** (Linux-only environment).
- Python `3.11` and `3.13` are **NOT RUN** locally.
- GitHub Actions CI workflows have **never executed** (require user push).
- Agent adapters (`skills/caliper/adapters/*`) are **Documented** only (scheduled for P9).
