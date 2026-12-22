# Caliper V2 Data Schemas

All persisted records live under `.caliper/` as UTF-8 JSON (with `\n` line endings) or append-only JSONL. Derived statistics are always stored separately from raw samples so statistics can be recomputed and verified (`caliper validate`).

## 1. Envelope Rules

Every persisted record must include:

- `schema_version`: string (e.g. `"1.0"`), versioned independently of the application version.
- Unique record ID: stable identifier (e.g. `project_id`, `benchmark_id`, `experiment_id`, `comparison_id`).
- UTC timestamp: ISO-8601 UTC timestamp (e.g. `detected_at`, `started_at`, `created_at`).
- `project_id`: links the record to its project.
- Source / execution reference: links derived records back to raw samples, command metadata, or environment IDs where applicable.

## 2. Core Record Shapes

### Project (`project.json`)

```
schema_version, project_id, name, languages[], frameworks[], build_systems[],
test_frameworks[], platform, detected_at
```

### Benchmark Run (`benchmarks/raw/` and `benchmarks/summaries/`)

```
schema_version, benchmark_id, project_id, name, category, status,
environment_id, started_at, metrics{<name>: {mean, median, stddev, min, max, p95}},
warmup_iterations, measurement_iterations
```

- Valid `status` values (D-11): `completed`, `failed`, `timed_out`, `interrupted`, `insufficient_samples`, `correctness_failed`.
- Only `completed` runs may become baselines.
- Percentiles are withheld below `1 / (1 - p)` samples (p90 >= 10, p95 >= 20, p99 >= 100); CIs require `n >= 10` (D-10).

### Experiment (`experiments/`)

```
schema_version, experiment_id, project_id, title, status, hypothesis,
baseline_benchmark_id, candidate_benchmark_id, correctness_status,
performance_verdict, decision, created_at
```

- Valid `decision` values: `keep`, `revert`, `revise`, `inconclusive`, `rejected`, `blocked`.

### Regression Result (`reports/` / `history/`)

```
schema_version, comparison_id, baseline_id, candidate_id, metric,
change_percent, direction, verdict, confidence
```

- Valid `verdict` values: `PASS`, `WARNING`, `FAIL`, `INCONCLUSIVE`, `BLOCKED`.
- Without a configured budget, a comparison can reach at most `WARNING` (D-19).

## 3. Versioning and Migration Rules

1. **Explicit schemas:** Validated with Pydantic v2; invalid records fail with actionable errors.
2. **Preserve unknown fields:** Compatible minor migrations must never silently drop unknown fields.
3. **Backup before migrating:** Any schema or config migration writes a timestamped backup to `.caliper/backups/` before modifying files.
4. **Immutable baselines and history:** Baselines are never overwritten; replacements create a new record with a `supersedes` link (`--replace`). Historical experiments and `history/events.jsonl` are never silently overwritten or auto-deleted.

## 4. Schema Introduction Matrix

| Record / Artifact | Location | Schema Version | Introduced In |
|---|---|---|---|
| Config (`.caliper/config.yaml`) | `.caliper/config.yaml` | `1.0` → `1.7` | P1 / G1 / G4 |
| Project metadata | `.caliper/project.json` | `1.0` | P2 |
| Benchmark definition | `.caliper/benchmarks/definitions/` | `1.0` | P3 |
| Benchmark raw & summary | `.caliper/benchmarks/{raw,summaries}/` | `1.0` | P3 / P4 |
| Baseline record | `.caliper/baselines/` | `1.0` | P3 / P4 |
| Profile result | `.caliper/profiles/` | `1.0` | P5 |
| Regression / comparison | `.caliper/regressions/` | `1.0` | P6 / FX1 |
| Experiment record | `.caliper/experiments/` | `1.0` | P7 |
| History event stream | `.caliper/history/events.jsonl` | `1.0` (hash-chained) | P8 / T5 |
| Optional SQLite index | `.caliper/database/caliper.sqlite` | rebuildable (`chain_meta`) | P8 / T5 |
| Calibration record | `.caliper/calibrations/cal-*.json` | `1.0` | T1 |
| Interleaved A/B session | `.caliper/ab/ab-*.json` | `1.0` | T4 |
| Profile diff JSON | stdout (`--json`) | `caliper.profile-diff/1` | I1 |
| Explain / Status JSON | stdout (`--json`) | `caliper.explain/1`, `caliper.status/1` | I3 |
| Diff review JSON | stdout (`--json`) | `caliper.review/1` | I4 |
