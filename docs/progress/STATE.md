# Caliper V2 Build State

- **Current Stage:** P9 complete (`2.0.0rc1` Release Candidate; ready for P10)
- **Active Branch:** `v2/p9`
- **Last Verified Commit:** pending P9 commit (previous: `004e554` on `v2/p8`)
- **Latest Version:** `2.0.0rc1` (wheel built and smoke-tested; not tagged or pushed)
- **Config Schema Version:** `1.5` (`1.0 -> 1.1 -> 1.2 -> 1.3 -> 1.4 -> 1.5` migrations registered)

## Environment Facts

- **OS / Arch:** Linux devbox `6.18.65 x86_64`
- **Python:** `3.12.16` (`.venv/bin/python`)
- **Tooling:** `pytest`, `ruff`, `mypy`, `pyyaml`, `pydantic`, `typer` in `.venv/bin/`
- **Not Run:** Windows, macOS, Python 3.11, Python 3.13, GitHub Actions CI, live coding-agent sessions (all 6 adapters are `Documented`)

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
  - `scripts/install_skill.py`, scenarios K–O (`NOT RUN`), `validate_package.py` (29/29), `tests/test_skill_package_p9.py`, `2.0.0rc1` wheel build & smoke test.
