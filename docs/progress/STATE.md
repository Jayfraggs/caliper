# Caliper build state

## Stages

| Stage | Status | Branch | Last commit | Report |
|---|---|---|---|---|
| P0 audit, rename, restructure | complete | `v2/p0` | (pending final commit) | [P0-report.md](reports/P0-report.md) |
| P1 toolkit foundation | not started | `v2/p1` | | |
| P2 project intelligence | not started | `v2/p2` | | |
| P3 benchmark core | not started | `v2/p3` | | |
| P4 runner, adapters, CLI | not started | `v2/p4` | | |
| P5 profiling engine | not started | `v2/p5` | | |
| P6 analysis and regression | not started | `v2/p6` | | |
| P7 guided optimisation | not started | `v2/p7` | | |
| P8 history and reporting | not started | `v2/p8` | | |
| P9 skill and agent adapters | not started | `v2/p9` | | |
| P10 hardening and release | not started | `v2/p10` | | |

## Current stage detail

- **Doing now:** P0 complete; ready for independent stage review and P1.
- **Done in this stage (task IDs):** T1, T2, T3, T4, T5, T6, T7.
- **Next:** Run `STAGE-REVIEW.md` on `v2/p0`, then start P1 on `v2/p1`.
- **Blockers / questions for the user:** None.

## Environment facts

- **Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (`main`)
- **OS / architecture:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **Python versions available:** Python `3.12.16` (tested with stdlib scripts in P0)
- **Tools available:** `git`, `pytest` (`/opt/pipx/bin/pytest`), `ruff` (`/opt/pipx/bin/ruff`), `mypy` (`/opt/pipx/bin/mypy`), `node` (`/opt/nvm/current/bin/node`), `cargo`/`rustc` (`/opt/cargo/bin/`); `py-spy` and `perf` absent.

## Deviations from the prompts or `docs/decisions.md`

- **D-25 / D-26:** Prompt pack lives at `docs/caliper-prompt-pack/` (excluded via `.git/info/exclude`) rather than `build-pack/`, and `scripts/check_repo_docs.py` / `scripts/check_identity.py` exclude `docs/caliper-prompt-pack/`.

## Known gaps carried forward

- Windows and macOS are **unverified** (Linux-only environment).
- Agent adapters (`skills/caliper/adapters/*`) are **Documented** only; live-agent discovery and `/caliper` invocation are **NOT RUN** (scheduled for P9).
- Scenario tests A–J in `skills/caliper/tests/scenario-tests.md` have not been run against a live coding agent.
