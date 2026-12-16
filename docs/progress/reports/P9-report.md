# Stage P9 Report & Stage Review — Skill Rewrite and Agent Adapters (`2.0.0rc1`)

## 1. Summary

Stage P9 delivers the V2 `SKILL.md` router, CLI workflow modules, compatibility matrix (`caliper doctor --json` version/schema reporting), reconciled V1/toolkit documentation, 6 agent adapters researched against current official documentation (`2026-12-16`), per-agent verification checklists, stdlib installer `scripts/install_skill.py`, full multi-Python / minimum-dependency matrix verification, and the `2.0.0rc1` release candidate.

## 2. Deliverables & Hardening Fixes

- **V2 Skill & Reconciled Modules (`skills/caliper/`):**
  - `SKILL.md` (75 lines, valid frontmatter, Toolkit mode via `caliper doctor --json` + Manual mode fallback).
  - `core/identity.md`, `core/capabilities.md`, `safety/permissions.md`, `compatibility.md`, and `workflows/{inspect,profile,benchmark,optimise,regression,report}.md`.
  - Reconciled V1 `benchmarks/regression-detection.md` and `benchmarks/performance-budgets.md` with `.caliper/budgets.yaml` and P6 verdicts.
- **Toolkit Compatibility & Bug Fixes (`src/caliper/`, `pyproject.toml`, `tests/`):**
  - `caliper doctor --json` emits `toolkit_version` (`2.0.0rc1`), `config_schema` (`1.5`), and `record_schemas`.
  - Fixed AMBER non-interactive approval bypass in `src/caliper/cli/optimise.py` (`reversible=(rec.tier == RiskTier.GREEN)`), caught while executing Scenario M.
  - Added `norecursedirs = ["fixtures", ...]` to `pyproject.toml` so clean `pytest -q` runs without `pytest-benchmark` do not collect `tests/fixtures/bench-pytest/test_bench.py`.
  - Stabilized `test_full_acceptance_workflow_with_real_p4_p6_p7` in `tests/test_optimisation_p7.py` to use `sys.executable` instead of pyenv bash shims.
- **Agent Adapters & Verification (`skills/caliper/adapters/`, `docs/verification/`):**
  - Updated `claude-code.md`, `opencode.md`, `codex.md`, `gemini-cli.md`, `portable-agents.md`, and added `antigravity.md` from official docs checked on `2026-12-16`.
  - Antigravity self-check (`list_skills`): `caliper` is not loaded in this active session (`skills/caliper/` is not installed in `.agents/skills/caliper/`), so all 6 adapters remain `Documented`.
  - Created `docs/verification/CHECKLIST-{antigravity,claude-code,opencode,codex,gemini-cli,portable-agents}.md` and evidence-only `docs/verification/LOG.md`.
- **Installer & Scenarios (`scripts/install_skill.py`, `tests/test_skill_package_p9.py`):**
  - Created `scripts/install_skill.py` (`--link`, `--force`).
  - Executed Scenarios K–O against the real `caliper` CLI in `tests/test_skill_package_p9.py::test_scenarios_k_to_o_real_cli_walkthrough` (labeled `"executed by the building agent, not an independent agent test"` in `scenario-tests.md`).
- **PyPI Distribution Name Check (D-05):** `https://pypi.org/pypi/caliper/json` returned HTTP `200` (taken); `https://pypi.org/pypi/caliper-perf/json` returned HTTP `404` (available).

## 3. Verification Results

All checks ran on Linux `6.18.65 x86_64`:

- **Python 3.12.16 (`.venv`):**
  - `.venv/bin/ruff check .`: **passed** (0 errors)
  - `.venv/bin/ruff format --check .`: **passed** (108 files formatted)
  - `.venv/bin/mypy --strict src`: **passed** (0 errors across 91 source files)
  - `.venv/bin/pytest -q`: **110 passed** in 66.35s
- **Python 3.11.18 (clean venv, no optional profilers):** **108 passed, 2 skipped** (`pytest_benchmark`, `pyperf`) in 56.40s
- **Python 3.11.18 (minimum deps `typer==0.12.5 click==8.1.8 pydantic==2.5.3 pyyaml==6.0.1`):** **108 passed, 2 skipped** in 58.19s
- **Python 3.13.18 (clean venv, no optional profilers):** **108 passed, 2 skipped** in 57.44s
- **Static & Doc Gates:**
  - `python3 -B skills/caliper/tests/validate_package.py`: **29/29 checks passed** (71 Markdown files)
  - `python3 scripts/check_repo_docs.py`: **4/4 checks passed**
  - `python3 scripts/check_identity.py`: **passed** (0 forbidden hits, 1 existing warning in `SOURCES-AND-INTEGRATION.md`)
  - `.github/workflows/{lint,tests}.yml`: valid YAML syntax; all Linux/Python steps executed locally.
- **Clean-venv wheel smoke test (`2.0.0rc1`):** **passed** (`caliper --version` -> `caliper 2.0.0rc1`, `caliper doctor --json` verified).

## 4. Stage Review & Honest Scope Boundaries

- **Why remaining items stay NOT RUN / unpushed per prompt pack rules:**
  - **Git push & tagging (`2.0.0rc1`) / GitHub Actions CI:** Explicitly prohibited for the agent by `00-MASTER-CONTEXT.md` §3.8, `DECISIONS.md` D-04, and `DECISIONS.md` D-18 ("Never push, tag... The agent may prepare tags and changelog but must not push or tag; the user does.").
  - **Windows & macOS:** **NOT RUN** (devbox is Linux x86_64; per `DECISIONS.md` D-24, Windows and macOS remain "designed for, unverified" until CI runs on those OSs).
  - **Live external coding-agent sessions (Scenarios A–O interactive & 6 adapters):** **NOT RUN** (no `claude`, `opencode`, `codex`, `gemini`, or user Antigravity session transcripts exist yet; adapters stay `Documented` per P9 §2 T6 & §3).
