# Caliper build state

## Stages

| Stage | Status | Branch | Last commit | Report |
|---|---|---|---|---|
| P0 audit, rename, restructure | complete | `v2/p0` | `0e6b1d9` | [P0-report.md](reports/P0-report.md) |
| P1 toolkit foundation | complete | `v2/p1` | (pending final commit) | [P1-report.md](reports/P1-report.md) |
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

- **Doing now:** P1 complete; ready for independent stage review and P2.
- **Done in this stage (task IDs):** T1–T11.
- **Next:** Push `v2/p1` to run GitHub Actions (Linux/Windows/macOS), optionally run `STAGE-REVIEW.md`, then start P2 on `v2/p2`.
- **Blockers / questions for the user:** None.

## Environment facts

- **Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (`main`)
- **OS / architecture:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- **Python versions available:** Python `3.12.16` (tested: latest deps + minimum deps); Python `3.11` and `3.13` not installed (**NOT RUN**).
- **Tools available:** `git`, `uv`, `pyenv`, `pytest` (`9.2.0`), `ruff` (`0.17.7`), `mypy` (`2.4.1`), `node`, `cargo`/`rustc`; `py-spy` and `perf` absent.

## Deviations from the prompts or `docs/decisions.md`

- **D-25 / D-26:** Prompt pack lives at `docs/caliper-prompt-pack/` (excluded via `.git/info/exclude`).
- **D-27:** Refined `docs/architecture.md` layering from L0–L7 to L0–L8 so `safety` and `integrations` sit at L2 strictly above `config`/`storage` (L1) and below `execution` (L3) / `environment` (L4).
- **PyYAML lower bound:** Bumped `pyyaml` minimum from `6.0` to `6.0.1` because `pyyaml==6.0` fails to build from sdist on Python 3.12 (`cython_sources` error); `pyyaml==6.0.1` passes all 40 tests.

## Known gaps carried forward

- Windows and macOS are **unverified** (Linux-only environment).
- Python `3.11` and `3.13` are **NOT RUN** locally.
- GitHub Actions CI workflows (`.github/workflows/tests.yml`, `.github/workflows/lint.yml`) have **never executed** (require user push).
- Agent adapters (`skills/caliper/adapters/*`) are **Documented** only; live-agent discovery and `/caliper` invocation are **NOT RUN** (scheduled for P9).
