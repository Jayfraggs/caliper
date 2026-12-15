# Configuration Reference

Caliper configuration lives at `.caliper/config.yaml` and is validated strictly using Pydantic v2 (`extra="forbid"`). Unknown keys in a same-version file fail validation with exit code `2`.

## Schema `1.1` Keys (P1 + P3)

```yaml
schema_version: "1.1"
project:
  name: auto
  root: "."
  detection: automatic
platform:
  target: auto
storage:
  backend: json
  directory: .caliper
  retain_raw_data: true
benchmarking:
  warmup_iterations: 5
  measurement_iterations: 30
  minimum_samples: 20
  timeout_seconds: 300
  save_raw_samples: true
  extra_env_vars: []
  reliability:
    max_cv_warning: 0.25
safety:
  autonomy: guarded
  allow_production_targets: false
  require_approval_for_dependencies: true
  require_approval_for_destructive_operations: true
  default_timeout_seconds: 300
  max_parallel_benchmarks: 1
```

| Key | Type / Allowed Values | Default | Description |
|---|---|---|---|
| `schema_version` | `"1.1"` | `"1.1"` | Config schema version (migrated from `"1.0"` with backup) |
| `project` | mapping | — | Project identification settings |
| `project.name` | non-empty string | `"auto"` | Project name (`auto` uses root directory name) |
| `project.root` | non-empty string | `"."` | Project root path |
| `project.detection` | `"automatic"` \| `"manual"` | `"automatic"` | Project detection mode |
| `platform` | mapping | — | Target platform settings |
| `platform.target` | `"auto"` \| `"linux"` \| `"windows"` \| `"macos"` | `"auto"` | Expected target OS |
| `storage` | mapping | — | Local storage settings |
| `storage.backend` | `"json"` | `"json"` | Canonical storage backend |
| `storage.directory` | non-empty string | `".caliper"` | Local Caliper data directory |
| `storage.retain_raw_data` | boolean | `true` | Retain raw samples for non-baseline runs (baselines always keep raw data) |
| `benchmarking` | mapping | — | Benchmark sampling and reliability settings |
| `benchmarking.warmup_iterations` | integer >= 0 | `5` | Default warmup iterations |
| `benchmarking.measurement_iterations` | integer >= 1 | `30` | Default measurement iterations |
| `benchmarking.minimum_samples` | integer >= 1 | `20` | Minimum completed samples required |
| `benchmarking.timeout_seconds` | integer >= 1 | `300` | Default benchmark timeout in seconds |
| `benchmarking.save_raw_samples` | boolean | `true` | Save raw sample files alongside summaries |
| `benchmarking.extra_env_vars` | list of strings | `[]` | Allowlisted env var names to capture in environment records |
| `benchmarking.reliability` | mapping | — | Reliability flag thresholds |
| `benchmarking.reliability.max_cv_warning` | float > 0 | `0.25` | Coefficient-of-variation threshold for `high_variance` warning |
| `safety` | mapping | — | Guarded autonomy and safety limits |
| `safety.autonomy` | `"guarded"` | `"guarded"` | Autonomy mode (`guarded` is the only accepted value) |
| `safety.allow_production_targets` | boolean | `false` | Whether production targets may be proposed (still RED) |
| `safety.require_approval_for_dependencies` | boolean | `true` | Require AMBER approval for dependency changes |
| `safety.require_approval_for_destructive_operations` | boolean | `true` | Require RED approval for destructive operations |
| `safety.default_timeout_seconds` | integer >= 1 | `300` | Default subprocess timeout in seconds |
| `safety.max_parallel_benchmarks` | integer >= 1 | `1` | Maximum parallel benchmark processes |

## Schema Migrations

- Migrations run on the raw YAML mapping so unknown fields in compatible records are preserved.
- Registered migration `1.0` → `1.1` adds `storage.retain_raw_data`, `safety.max_parallel_benchmarks`, and `benchmarking.*`.
- Before modifying `.caliper/config.yaml`, a backup is written to `.caliper/backups/<timestamp>-config.yaml`.
- Downgrades and versions newer than supported are rejected with an error.
