# Storage Layout, Retention, and Optional SQLite Index

Caliper stores all authoritative data in human-inspectable JSON and append-only JSONL files under `.caliper/`.

## 1. Canonical Directory Layout

```text
.caliper/
├── config.yaml                 # Project configuration (schema 1.7)
├── budgets.yaml                # Optional performance budgets
├── project.json                # Project inspection metadata
├── backups/                    # Timestamped config backups before migrations
├── benchmarks/
│   ├── definitions/*.yaml      # Benchmark definitions
│   ├── summaries/run-*.json    # Immutable benchmark run summaries
│   └── raw/run-*/*.json        # Raw sample arrays
├── baselines/<name>/
│   ├── base-*.json             # Immutable baseline records
│   └── current.json            # Pointer to active baseline
├── regressions/cmp-*.json      # Versioned comparison/regression records
├── calibrations/cal-*.json     # Noise floor and MDE calibration records
├── ab/ab-*.json                # Interleaved A/B session records
├── environments/env-*.json     # Captured hardware/OS/runtime snapshots
├── profiles/prof-*.json        # Normalised profile records + preserved raw outputs
├── experiments/
│   ├── exp-*.json              # Experiment lifecycle records
│   └── outputs/*.log           # Correctness check logs
├── history/
│   ├── events.jsonl            # Append-only hash-chained event stream
│   └── checkpoint.json         # Optional sealed chain checkpoint
├── reports/
│   ├── index.json              # Atomic report index
│   └── *.{md,json}             # Derived reports with verifiable evidence links
├── database/caliper.sqlite     # Optional, rebuildable SQLite index (never authoritative)
└── cache/                      # Ephemeral cache and run.lock
```

## 2. What to Commit to Git

- **Commit:** `.caliper/config.yaml`, `.caliper/budgets.yaml`, `.caliper/benchmarks/definitions/`, `.caliper/baselines/` (if sharing team baselines).
- **Do not commit (`.gitignore`):** `.caliper/cache/`, `.caliper/database/caliper.sqlite`, `.caliper/backups/`, and large transient `benchmarks/raw/` or `profiles/` artifacts unless needed for audit.

## 3. Explicit Retention (`caliper history prune`)

- `storage.retention` (`raw_data_days`, `reports_days`, `profiles_days`, `cache_days`) is **advisory**: nothing is ever deleted automatically.
- `caliper history prune` runs in **dry-run mode by default** and only considers `raw_data` (not referenced by any baseline or experiment), `reports`, `profiles`, and `cache`.
- `baselines`, `experiments`, and `history/events.jsonl` are **protected** and can never be selected for pruning.
- Applying deletions (`--apply`) requires `SafetyPolicy` approval (non-interactive runs deny with exit `7` unless an explicit scope token is provided).

## 4. Tamper-Evident Hash Chain (`caliper history events --verify`, `seal`)

- Production writers (`BenchmarkStore.save_run`, `save_regression_result`, `ExperimentStore.save`, approvals, and pruning) append via the L1 `append_chained_event` writer with `chain={seq, prev_hash, hash}` and `record_sha256` where a record file is referenced.
- Legacy unchained lines remain readable before the first `chain_started` marker.
- See [history-integrity.md](history-integrity.md) for verification limits (tamper-evident, not tamper-proof without an external checkpoint).

## 5. Optional SQLite Index (`caliper history reindex`)

- Disabled by default (`storage.sqlite_index: false`).
- When enabled, `.caliper/database/caliper.sqlite` accelerates queries (and mirrors the chain tip in `chain_meta`) while returning results identical to canonical JSON/JSONL.
- If the SQLite file is missing or corrupted, queries fall back seamlessly to canonical JSON/JSONL; `caliper validate` reports drift, and `caliper history reindex` rebuilds the index from canonical files.
