# Caliper build state

## Stages

| Stage | Status | Branch | Last commit | Report |
|---|---|---|---|---|
| P0 audit, rename, restructure | complete | `v2/p0` | `0e6b1d9` | [P0-report.md](reports/P0-report.md) |
| P1 toolkit foundation | complete | `v2/p1` | `09e2543` | [P1-report.md](reports/P1-report.md) |
| P2 project intelligence | complete | `v2/p2` | (pending final commit) | [P2-report.md](reports/P2-report.md) |
| P3 benchmark core | not started | `v2/p3` | | |
| P4 runner, adapters, CLI | not started | `v2/p4` | | |
| P5 profiling engine | not started | `v2/p5` | | |
| P6 analysis and regression | not started | `v2/p6` | | |
| P7 guided optimisation | not started | `v2/p7` | | |
| P8 history and reporting | not started | `v2/p8` | | |
| P9 skill and agent adapters | not started | `v2/p9` | | |
| P10 hardening and release | not started | `v2/p10` | | |

## Current stage detail

- **Doing now:** P2 complete; ready for independent stage review and P3.
- **Done in this stage (task IDs):** T1–T8.
- **Next:** Run `STAGE-REVIEW.md` on `v2/p2` (optional) or push `v2/p2`, then start P3 on `v2/p3`.
- **Blockers / questions for the user:** None.

## Environment facts

- **Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (`main`)
- **OS / architecture:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **Python versions available:** Python `3.12.16` (tested); Python `3.11` and `3.13` not installed (**NOT RUN**).
- **Tools available:** `git`, `node`, `rustc`, `cargo`, `go`, `java`, `dotnet`, `gcc`, `clang`, `uv`, `pytest`, `ruff`, `mypy`; `py-spy` and `perf` absent.

## Deviations from the prompts or `docs/decisions.md`

- **D-27 (updated in P2):** Layering refined to L0–L9 so `detection` (L5) sits strictly above `environment` (L4).

## Known gaps carried forward

- Windows and macOS are **unverified** (Linux-only environment).
- Python `3.11` and `3.13` are **NOT RUN** locally.
- GitHub Actions CI workflows have **never executed** (require user push).
- Agent adapters (`skills/caliper/adapters/*`) are **Documented** only; live-agent discovery and `/caliper` invocation are **NOT RUN** (scheduled for P9).
