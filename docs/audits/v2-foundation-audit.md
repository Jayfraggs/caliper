# V2 Foundation Audit

> Retrospective audit written after implementation of P0–P10 and FX1; it describes the code as it is, not a pre-implementation plan.

## Architecture (Actual Code)

Strict downward layering (enforced by `tests/test_architecture_and_docs.py`):
- **L0:** `models/`, `utils/`
- **L1:** `config/` (schema `1.5`, migrations in `src/caliper/config/migrations.py`), `storage/` (`src/caliper/storage/json_storage.py`, `locking.py`)
- **L2:** `safety/policy.py`, `integrations/`
- **L3:** `execution/runner.py` (`CommandRunner`, the sole `subprocess` importer)
- **L4:** `environment/` (hardware, git info, comparability, doctor)
- **L5:** `detection/` (`file_index.py`, `monorepo.py`, `detectors.py`, `inspect_service.py`)
- **L6:** `benchmarking/`, `profiling/`
- **L7:** `analysis/`, `comparison/`, `regression/`
- **L8:** `experiments/`, `history/`, `reporting/`
- **L9:** `cli/`

## Reusable Components

- `CommandRunner` (`src/caliper/execution/runner.py`): argument-array execution, timeouts, output caps, env key recording, redaction, process-tree cleanup.
- `JsonStorage` (`src/caliper/storage/json_storage.py`): atomic writes, exclusive-create records, JSONL locking (Windows byte-1024 lock workaround in `locking.py`).
- `SafetyPolicy` (`src/caliper/safety/policy.py`): GREEN/AMBER/RED enforcement with approval history logging.

## Refactoring & Platform Concerns

- `src/caliper/detection/detectors.py` uses module-level `_detect_*` functions; FX2 T4 wraps them behind a formal detector contract with failure isolation.
- `src/caliper/cli/baseline.py` and `src/caliper/cli/report.py` are thin orchestration layers; keep business logic in L6–L8.
- Windows file locking skips `unlink()` in `locking.py` to avoid `WinError 32`; lock files remain harmlessly in place.

## Dependencies

- Runtime dependencies remain minimal: `typer>=0.12.5`, `pydantic>=2.5.3`, `pyyaml>=6.0.1`.
- Optional profilers/benchmark frameworks are never required at install or core-test time.
