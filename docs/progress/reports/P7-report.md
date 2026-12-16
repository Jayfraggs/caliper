# Stage P7 Report — Guided Optimisation Engine

## 1. Summary

Stage P7 implements the guided optimisation experiment lifecycle as an enforceable, restart-safe state machine with hard gates 1–5, `SafetyPolicy` approval checkpoints, `change_type` + diff-based risk escalation, optional read-only Git capture (with non-Git hash and `recovery_plan` fallback), history-aware prior failure surfacing, config `1.4`, and the `caliper optimise` CLI.

## 2. Deliverables Implemented

- **Config `1.4` (`src/caliper/config/`):** Added `OptimisationConfig` (`execution_mode="guided"`, `require_baseline=True`, `require_correctness_tests=True`, `auto_revert_failed_changes=False`, `sensitive_file_patterns`) and `_migrate_1_3_to_1_4`.
- **Experiment Models & Store (`src/caliper/experiments/models.py`, `store.py`):** Schema `1.0` `ExperimentRecord` persisted atomically to `.caliper/experiments/<exp_id>.json`, transition log, append-only `history/events.jsonl` events, and `find_prior_failures` (`"historical records are evidence, not universal truths"`).
- **State Machine & Hard Gates (`src/caliper/experiments/state_machine.py`):**
  - 15-state `ALLOWED_TRANSITIONS` table (`identified` → `baselined` → `hypothesised` → `proposed` → (`awaiting_approval` → `approved` | `denied`) → `applied` → `correctness_checked` → `candidate_benchmarked` → `compared` → `decided` → `recorded`, plus `aborted` and `blocked`).
  - Hard gates 1–5 enforced on transitions and decisions.
- **Risk Classification & Git Integration (`risk.py`, `git_state.py`):**
  - `classify_change_type` (unknown defaults to `RED`) + `inspect_diff_escalations` (dependency manifests → `AMBER`, removed/skipped tests or sensitive files → `RED`, out-of-scope warnings).
  - Read-only `CommandRunner` Git inspection (never mutates Git); non-Git SHA-256 hashing + `revert_safety="unknown"` requiring written `recovery_plan`; dirty-tree acknowledgement.
- **CLI (`src/caliper/cli/optimise.py`):** `caliper optimise` (`start`, `status`/`list`, `show`, `baseline`, `hypothesis`, `propose`, `approve`, `deny`, `record-change`, `check`, `candidate`, `compare`, `decide`, `abort`) with `--dry-run` and `--json` (`caliper.optimise/1`).
- **Docs:** Created `docs/optimisation.md` (with P9 command sequence); updated `docs/safety.md`, `docs/configuration.md`, `docs/cli-reference.md`, `docs/schemas.md`, `README.md`, and `CHANGELOG.md`.

## 3. Verification Results

All checks ran on Linux `6.18.65 x86_64`, Python `3.12.16`:

- `.venv/bin/ruff check .`: **passed** (0 errors)
- `.venv/bin/ruff format --check .`: **passed** (98 files formatted)
- `.venv/bin/mypy --strict src`: **passed** (0 errors across 83 source files)
- `.venv/bin/pytest -q`: **102 passed** in 71.27s (including exhaustive transition matrix, hard gates 1–5 bypass tests, crash-resume, interactive/non-interactive approvals, Git present/absent/dirty, diff escalation, history surfacing, and full real P4/P6/P7 acceptance workflow)
- `python3 scripts/check_repo_docs.py`: **4/4 checks passed** (39 Markdown files)
- `python3 scripts/check_identity.py`: **passed** (0 forbidden hits, 1 existing warning in `SOURCES-AND-INTEGRATION.md`)
- **Not Run:** Windows, macOS, Python 3.11, Python 3.13, GitHub Actions CI.
