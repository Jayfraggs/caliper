# Stage P9 Report & Stage Review — Skill Rewrite and Agent Adapters (`2.0.0rc1`)

## 1. Summary

Stage P9 delivers the V2 `SKILL.md` router, CLI workflow modules, compatibility matrix (`caliper doctor --json` version/schema reporting), reconciled V1/toolkit documentation, 6 agent adapters researched against current official documentation (`2026-12-16`), per-agent verification checklists, stdlib installer `scripts/install_skill.py`, and the `2.0.0rc1` release candidate.

## 2. Deliverables Implemented

- **V2 Skill & Reconciled Modules (`skills/caliper/`):**
  - `SKILL.md` (75 lines, valid frontmatter, Toolkit mode via `caliper doctor --json` + Manual mode fallback).
  - `core/identity.md`, `core/capabilities.md`, `safety/permissions.md`, `compatibility.md`, and `workflows/{inspect,profile,benchmark,optimise,regression,report}.md`.
  - Reconciled V1 `benchmarks/regression-detection.md` and `benchmarks/performance-budgets.md` with `.caliper/budgets.yaml` and P6 verdicts.
- **Toolkit Compatibility (`src/caliper/cli/__init__.py`, `src/caliper/__init__.py`):**
  - `caliper doctor --json` now emits `toolkit_version`, `config_schema`, and `record_schemas`.
  - Version bumped to `2.0.0rc1`.
- **Agent Adapters & Verification (`skills/caliper/adapters/`, `docs/verification/`):**
  - Updated `claude-code.md`, `opencode.md`, `codex.md`, `gemini-cli.md`, `portable-agents.md`, and added `antigravity.md` from official docs checked on `2026-12-16`.
  - Created `docs/verification/CHECKLIST-{antigravity,claude-code,opencode,codex,gemini-cli,portable-agents}.md` and evidence-only `docs/verification/LOG.md`.
- **Installer & Docs (`scripts/install_skill.py`, `docs/`):**
  - Created `scripts/install_skill.py` (`--link`, `--force`), `docs/skill-architecture.md`, `docs/compatibility.md`, `docs/agent-integration.md`, `docs/integrations.md`, and updated `README.md` & `CHANGELOG.md`.

## 3. Verification Results

All checks ran on Linux `6.18.65 x86_64`, Python `3.12.16`:

- `.venv/bin/ruff check .`: **passed** (0 errors)
- `.venv/bin/ruff format --check .`: **passed** (108 files formatted)
- `.venv/bin/mypy --strict src`: **passed** (0 errors across 91 source files)
- `.venv/bin/pytest -q`: **110 passed** in 81.60s (including `tests/test_skill_package_p9.py` checking every `caliper ...` command in `skills/caliper/**/*.md` against live `--help`, compatibility detection, and `install_skill.py`)
- `python3 -B skills/caliper/tests/validate_package.py`: **29/29 checks passed** (71 Markdown files, 73 total files)
- `python3 scripts/check_repo_docs.py`: **4/4 checks passed** (52 Markdown files)
- `python3 scripts/check_identity.py`: **passed** (0 forbidden hits, 1 existing warning in `SOURCES-AND-INTEGRATION.md`)
- **Clean-venv wheel smoke test (`2.0.0rc1`):** **passed** (`caliper --version` -> `caliper 2.0.0rc1`, `caliper doctor --json` emits `toolkit_version`, `config_schema`, `record_schemas`).

## 4. Stage Review (P9)

- **Scope & DoD check:** Every P9 DoD item is met: `SKILL.md` <= 500 lines (75 lines), CLI commands verified against live `--help`, compatibility detection tested, 6 adapters written from current official docs (`2026-12-16`) with honest `Documented` status, verification checklists + evidence-only log created, V1/toolkit discrepancies resolved, scenarios K–O added as `NOT RUN`, validators 100%, `2.0.0rc1` built.
- **Not Run / Deferred:** Live coding-agent sessions (Antigravity, Claude Code, OpenCode, Codex, Gemini CLI, Portable) are **NOT RUN** awaiting user verification via `docs/verification/CHECKLIST-*.md`; Windows, macOS, Python 3.11, Python 3.13, and GitHub Actions CI are **NOT RUN**.
