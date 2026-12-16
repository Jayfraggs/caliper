# Stage P8 Report — Performance History and Reporting (`2.0.0b1`)

## 1. Summary

Stage P8 completes Caliper's Beta feature set (`2.0.0b1`): canonical JSON/JSONL history & trend queries (`caliper history`), deterministic Markdown/JSON report generation with verifiable evidence links (`caliper report`), explicit policy-gated retention (`caliper history prune`), an optional rebuildable SQLite index (`caliper history reindex`), config `1.5`, complete `caliper validate` checks, and `docs/storage.md`.

## 2. Deliverables Implemented

- **Config `1.5` (`src/caliper/config/`):** Added `StorageRetentionConfig` (`raw_data_days=90`, `reports_days=90`, `profiles_days=90`, `cache_days=30`), `storage.sqlite_index=False`, and `ReportingConfig` (`formats=["markdown", "json"]`, `output_directory=".caliper/reports"`) with `_migrate_1_4_to_1_5`.
- **History Queries (`src/caliper/history/queries.py`):** Canonical queries for `runs`, `baselines` (current + superseded), `experiments`, `profiles`, `events`, `env-diff`, and `trends` (medians, intervals, sample counts, `env_changed`, flags, sparkline, and `"historical records are evidence, not universal truths"` label).
- **Retention (`src/caliper/history/retention.py`):** Dry-run-by-default `plan_prune` / `execute_prune` strictly limited to `raw_data` (unreferenced by baselines/experiments), `reports`, `profiles`, and `cache`; protected categories (`baselines`, `experiments`, `history`) rejected; deletions gated by `SafetyPolicy`.
- **Optional SQLite Index (`src/caliper/history/sqlite_index.py`):** Stdlib `sqlite3` index at `.caliper/database/caliper.sqlite`, rebuildable via `caliper history reindex`, parity-tested against canonical JSON, with automatic fallback when missing or corrupted.
- **Reports (`src/caliper/reporting/generator.py`):** Deterministic `run`, `comparison`, `experiment`, `profile`, and `summary` reports in Markdown + JSON, with verifiable `evidence_links` and atomic `.caliper/reports/index.json`.
- **CLI & Validation (`src/caliper/cli/history.py`, `report.py`, `__init__.py`):** Registered `caliper history` (`caliper.history/1`) and `caliper report` (`caliper.report/1`), and extended `caliper validate` to check report artifacts/links, SQLite drift, experiment references, and orphaned raw directories.
- **Beta Candidate (`2.0.0b1`):** Updated `src/caliper/__init__.py` and `pyproject.toml`, built `caliper_perf-2.0.0b1-py3-none-any.whl`, and smoke-tested the README Quick start in a clean venv.

## 3. Verification Results

All checks ran on Linux `6.18.65 x86_64`, Python `3.12.16`:

- `.venv/bin/ruff check .`: **passed** (0 errors)
- `.venv/bin/ruff format --check .`: **passed** (107 files formatted)
- `.venv/bin/mypy --strict src`: **passed** (0 errors across 91 source files)
- `.venv/bin/pytest -q`: **106 passed** in 74.26s (including 2,500-event large-store query test, report link-resolution & determinism tests, retention protection & SafetyPolicy tests, SQLite parity/corruption/reindex tests, and `validate` completeness tests)
- `python3 scripts/check_repo_docs.py`: **4/4 checks passed** (40 Markdown files)
- `python3 scripts/check_identity.py`: **passed** (0 forbidden hits, 1 existing warning in `SOURCES-AND-INTEGRATION.md`)
- **Clean-venv wheel smoke test (`2.0.0b1`):** **passed** (`init`, `inspect`, `benchmark new`, `benchmark --save-baseline`, `history trends`, `report --kind summary`, `validate`).
- **Not Run:** Windows, macOS, Python 3.11, Python 3.13, GitHub Actions CI.
