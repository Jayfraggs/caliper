# Caliper V2 Build State

- **Current Stage:** P9 complete (`2.0.0rc1` Release Candidate; ready for P10)
- **Active Branch:** `v2/p9`
- **Last Verified Commit:** pending P9 hardening commit (previous: `3a49d76` on `v2/p9`)
- **Latest Version:** `2.0.0rc1` (wheel built and smoke-tested; not tagged or pushed per D-04/D-18)
- **Config Schema Version:** `1.5` (`1.0 -> 1.1 -> 1.2 -> 1.3 -> 1.4 -> 1.5` migrations registered)

## Environment Facts

- **OS / Arch:** Linux devbox `6.18.65 x86_64`
- **Python Verified:** `3.11.18` (latest & min-deps `typer==0.12.5`/`click==8.1.8`/`pydantic==2.5.3`/`pyyaml==6.0.1`), `3.12.16`, `3.13.18`
- **Tooling:** `pytest`, `ruff`, `mypy`, `pyyaml`, `pydantic`, `typer` in `.venv/bin/` and `uv` Python 3.11/3.13 clean venvs
- **Not Run (per prompt pack rules):** Windows & macOS (D-24), GitHub Actions CI & tagging/pushing (00-MASTER-CONTEXT §3.8, D-04, D-18), live external coding-agent sessions (all 6 adapters remain `Documented` until user pastes transcripts in `docs/verification/LOG.md`)

## Completed Stages

- **P0 (`v2/p0`, `0e6b1d9`):** Repository audit, identity rename, V1 doc archival.
- **P1 (`v2/p1`, `09e2543`):** Package scaffold, config `1.0`, `init`/`doctor`, storage, safety.
- **P2 (`v2/p2`, `cb57212`):** Project detection (`caliper inspect`), capability registry (`caliper integrations`).
- **P3 (`v2/p3`, `58dd640`):** Benchmark definitions, sampling plans, R-7 stats, config `1.1`, `BenchmarkStore`, baselines.
- **P4 (`v2/p4`, `5f51196`, `2.0.0a1`):** `BenchmarkExecutor`, adapters, `caliper benchmark` & `caliper baseline` CLI.
- **P5 (`v2/p5`, `b867ccc`):** Profiling engine (`caliper profile`), config `1.2`, `cProfile`/`tracemalloc`/`node-cpuprof` + fixture adapters.
- **P6 (`v2/p6`, `6459051`):** Regression engine (`caliper compare`, `caliper regression`), budgets, 8-factor analysis ranking, config `1.3`.
- **P7 (`v2/p7`, `ebce91a`):** Guided optimisation engine (`caliper optimise`), 15-state machine, hard gates 1–5, risk/approvals, config `1.4`.
- **P8 (`v2/p8`, `004e554`, `2.0.0b1`):** History queries, retention pruning, optional SQLite index, deterministic reporting, complete `validate`, config `1.5`.
- **P9 (`v2/p9`, `2.0.0rc1`):**
  - V2 `skills/caliper/SKILL.md` router (`<= 500` lines), `core/identity.md`, `core/capabilities.md`, `safety/permissions.md`, `compatibility.md`, 6 CLI `workflows/*.md`, V1/toolkit discrepancy resolution.
  - `caliper doctor --json` extended with `toolkit_version`, `config_schema`, and `record_schemas`.
  - 6 agent adapters (`antigravity`, `claude-code`, `opencode`, `codex`, `gemini-cli`, `portable-agents`) updated from official docs (`2026-12-16`), `docs/verification/CHECKLIST-*.md`, evidence-only `docs/verification/LOG.md`.
  - `scripts/install_skill.py`, Scenarios K–O self-executed against real CLI (`test_scenarios_k_to_o_real_cli_walkthrough`), `validate_package.py` (29/29), Python 3.11/3.12/3.13 + min-deps matrix green, AMBER non-interactive approval fix in `src/caliper/cli/optimise.py`, and PyPI availability verified (`caliper` 200, `caliper-perf` 404).

## Proof Pack Progress (`caliper-proof-pack`)

| Prompt | Status | Branch | Last commit | Report | CI run (URL) |
|---|---|---|---|---|---|
| X0 foundations and matrix | complete | `main` (`proof/x0`) | `a12fe91` | `docs/progress/reports/X0-report.md` | https://github.com/Jayfraggs/caliper/actions/runs/51290626110 (**38/38 PASS**) |
| X1a fixtures A | complete | `main` (`proof/x1a`) | `a12fe91` | `docs/progress/reports/X1a-report.md` | https://github.com/Jayfraggs/caliper/actions/runs/51290607518 (**10/10 PASS**) |
| X1b fixtures B | complete | `main` (`proof/x1b`) | `a12fe91` | `docs/progress/reports/X1b-report.md` | `38/38` Proof Matrix + `10/10` Tests PASS |
| X2 language scenario matrix | complete with gaps | `proof/x2` | `5ac6381` | `docs/progress/reports/X2-report.md` | `24/24` consistent ([`51313144250`](https://github.com/Jayfraggs/caliper/actions/runs/51313144250)); **20× flake `240/240` PASS, 0 flakes** ([`51374500324`](https://github.com/Jayfraggs/caliper/actions/runs/51374500324)) |
| X3 conformance suites | complete with gaps | `proof/x3` | `6681b57` | `docs/progress/reports/X3-report.md` | [`51313144250`](https://github.com/Jayfraggs/caliper/actions/runs/51313144250) (54/70 per OS; caught `X3-7` Win `cp1252`) |
| X4 platform, install, portability | complete with gaps | `proof/x4` | `1862064`+ | `docs/progress/reports/X4-report.md` | **3×3 + Alpine `7/7` PASS** ([`51378812226`](https://github.com/Jayfraggs/caliper/actions/runs/51378812226)); 9-cell matrix [`51375524449`](https://github.com/Jayfraggs/caliper/actions/runs/51375524449) |
| X5 chaos and robustness | complete with gaps | `proof/x5` | `1966ca8` | `docs/progress/reports/X5-report.md` | [`51385857166`](https://github.com/Jayfraggs/caliper/actions/runs/51385857166) (Linux/macOS `21/25`, Win `18/24`; caught `X5-5`) |
| X6 statistical validation | complete with gaps | `proof/x6` | `383102b` | `docs/progress/reports/X6-report.md` | [`51402106779`](https://github.com/Jayfraggs/caliper/actions/runs/51402106779) (macOS/Win **PASS**; Ubuntu `X6-1` runner noise) |
| X7 corpus and drift | complete | `proof/x7` | `5b65235` | `docs/progress/reports/X7-report.md` | **PASS** ([`51406736295`](https://github.com/Jayfraggs/caliper/actions/runs/51406736295) + canary [`51406741137`](https://github.com/Jayfraggs/caliper/actions/runs/51406741137)) |
| X8 suite sabotage | complete with gaps | `proof/x8` | `609559b` | `docs/progress/reports/X8-report.md` | **`75/75` reqs covered**; sabotage [`51407431568`](https://github.com/Jayfraggs/caliper/actions/runs/51407431568) (`5/10` Linux caught) |
| X9 BEFORE run | complete | `proof/x9` | `fd3ae11` | `docs/progress/reports/X9-report.md` | **30-cell BEFORE** [`51432478884`](https://github.com/Jayfraggs/caliper/actions/runs/51432478884) (`1,297` records, SHA-256 verified, `0` unclassified) |
| X10 fix loop | complete | `proof/x10` | `7101b01` | `docs/progress/reports/X10-report.md` | **60 `red->green` flips** in `after-1` ([`51446298375`](https://github.com/Jayfraggs/caliper/actions/runs/51446298375)) |
| X11 AFTER runs and showcase | complete with gaps | `proof/x11` | `3b08058` | `docs/progress/reports/X11-report.md` | `after-1` verified ([`51446298375`](https://github.com/Jayfraggs/caliper/actions/runs/51446298375)); Windows-fix CI [`51453345971`](https://github.com/Jayfraggs/caliper/actions/runs/51453345971) |
| X12 site and publish gate | complete | `proof/x12` | pending commit | `docs/progress/reports/X12-report.md` | 13-rule `proof/gate.py` + 12-page `proof/site/build.py` + preview/publish workflows (`6/6` tests PASS); nothing deployed |

- **Product baseline commit (before X0):** `8153fe3` (`v2/cleanup`, `2.0.0rc1`)
- **Repository visibility:** `Jayfraggs/caliper` is `PUBLIC` (verified `2026-12-23`)
- **Pre-registered statistics file (`proof/stat-criteria.yaml`):** committed alone at `951b262` (`"pre-register statistical criteria"`)
- **Toolchains unavailable / allowed absent:** `samply` (`perf_event_paranoid=2` on Linux / not provisioned), `perf` (non-Linux & restricted on Linux hosted runners), `valgrind` (Windows / Apple Silicon macOS), `py-spy` (macOS/Windows)
