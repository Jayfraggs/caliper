# Configuration Reference

Caliper configuration lives at `.caliper/config.yaml` and is validated strictly using Pydantic v2 (`extra="forbid"`). Unknown keys in a same-version file fail validation with exit code `2`.

## Schema `1.7` Keys

```yaml
schema_version: "1.7"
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
profiling:
  default_mode: auto
  timeout_seconds: 600
  preserve_original_output: true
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
| `schema_version` | `"1.7"` | `"1.7"` | Config schema version (migrated from `"1.0"`–`"1.6"` with backup) |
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
| `storage.sqlite_index` | boolean | `false` | Enable optional rebuildable SQLite query index |
| `storage.retention` | mapping | — | Advisory retention thresholds (only used by explicit `caliper history prune`) |
| `storage.retention.raw_data_days` | integer >= 1 | `90` | Days before unreferenced raw data becomes prune-eligible |
| `storage.retention.reports_days` | integer >= 1 | `90` | Days before derived reports become prune-eligible |
| `storage.retention.profiles_days` | integer >= 1 | `90` | Days before profile artifacts become prune-eligible |
| `storage.retention.cache_days` | integer >= 1 | `30` | Days before cache files become prune-eligible |
| `benchmarking` | mapping | — | Benchmark sampling and reliability settings |
| `benchmarking.warmup_iterations` | integer >= 0 | `5` | Default warmup iterations |
| `benchmarking.measurement_iterations` | integer >= 1 | `30` | Default measurement iterations |
| `benchmarking.minimum_samples` | integer >= 1 | `20` | Minimum completed samples required |
| `benchmarking.timeout_seconds` | integer >= 1 | `300` | Default benchmark timeout in seconds |
| `benchmarking.save_raw_samples` | boolean | `true` | Save raw sample files alongside summaries |
| `benchmarking.extra_env_vars` | list of strings | `[]` | Allowlisted env var names to capture in environment records |
| `benchmarking.reliability` | mapping | — | Reliability flag thresholds |
| `benchmarking.reliability.max_cv_warning` | float > 0 | `0.25` | Coefficient-of-variation threshold for `high_variance` warning |
| `profiling` | mapping | — | Profiling defaults and preservation rules |
| `profiling.default_mode` | `"auto"` \| `"cpu"` \| `"memory"` \| `"allocation"` | `"auto"` | Default profiling mode |
| `profiling.timeout_seconds` | integer >= 1 | `600` | Default profiler timeout in seconds |
| `profiling.preserve_original_output` | `true` | `true` | Always preserve raw profiler output byte-for-byte (`false` rejected) |
| `analysis` | mapping | — | Statistical analysis defaults |
| `analysis.confidence_level` | `0 < float < 1` | `0.95` | Bootstrap confidence level for regression intervals |
| `analysis.minimum_samples` | integer >= 2 | `20` | Minimum samples per run when no budget overrides it |
| `analysis.flag_high_variance` | boolean | `true` | Flag high-variance runs during analysis |
| `regression` | mapping | — | Regression evaluation defaults |
| `regression.default_policy` | `"warning"` \| `"fail"` \| `"strict"` | `"warning"` | Default policy mapping verdicts to exit codes |
| `regression.compare_environment` | boolean | `true` | Require comparable environments before asserting PASS/WARNING/FAIL |
| `regression.require_correctness_tests` | boolean | `true` | Block comparisons when correctness tests failed |
| `optimisation` | mapping | — | Guided optimisation lifecycle settings |
| `optimisation.execution_mode` | `"guided"` | `"guided"` | Execution mode (`guided` is the only accepted value) |
| `optimisation.require_baseline` | boolean | `true` | Require an attached baseline before hypothesis/proposal |
| `optimisation.require_correctness_tests` | boolean | `true` | Require passing correctness check before candidate benchmarking and `keep` |
| `optimisation.auto_revert_failed_changes` | `false` | `false` | Caliper never auto-reverts code (`true` rejected) |
| `optimisation.sensitive_file_patterns` | list of strings | `["auth", ...]` | Substring patterns that escalate touched files to `RED` |
| `reporting` | mapping | — | Derived report generation settings |
| `reporting.formats` | list of `"markdown"` \| `"json"` | `["markdown", "json"]` | Output formats generated by `caliper report` |
| `reporting.output_directory` | non-empty string | `".caliper/reports"` | Directory for derived reports and `index.json` |
| `safety` | mapping | — | Guarded autonomy and safety limits |
| `safety.autonomy` | `"guarded"` | `"guarded"` | Autonomy mode (`guarded` is the only accepted value) |
| `safety.allow_production_targets` | boolean | `false` | Whether production targets may be proposed (still RED) |
| `safety.require_approval_for_dependencies` | boolean | `true` | Require AMBER approval for dependency changes |
| `safety.require_approval_for_destructive_operations` | boolean | `true` | Require RED approval for destructive operations |
| `safety.default_timeout_seconds` | integer >= 1 | `300` | Default subprocess timeout in seconds |
| `safety.max_parallel_benchmarks` | integer >= 1 | `1` | Maximum parallel benchmark processes |

## Schema Migrations

- Migrations run on the raw YAML mapping so unknown fields in compatible records are preserved.
- Registered migrations: `1.0` → `1.1` (`storage.retain_raw_data`, `safety.max_parallel_benchmarks`, `benchmarking.*`), `1.1` → `1.2` (`profiling.*`), `1.2` → `1.3` (`analysis.*`, `regression.*`), `1.3` → `1.4` (`optimisation.*`), `1.4` → `1.5` (`storage.sqlite_index`, `storage.retention.*`, `reporting.*`), `1.5` → `1.6` (`mcp.*`), and `1.6` → `1.7` (`safety.load_test_*`).
- Before modifying `.caliper/config.yaml`, a backup is written to `.caliper/backups/<timestamp>-config.yaml`.
- Downgrades and versions newer than supported are rejected with an error.

## Key Mapping (Original Sketch → Shipped Schema)

| If you expected | Use instead |
| --- | --- |
| `execution.default_timeout_seconds` | `safety.default_timeout_seconds` |
| `execution.capture_output` | Always enabled in `CommandRunner` (bounded byte cap) |
| `safety.max_parallel_processes` | `safety.max_parallel_benchmarks` |

## `mcp` (Schema `1.6`)

| Key | Default | Meaning |
| --- | --- | --- |
| `mcp` | section | Optional stdio MCP server settings (see [mcp.md](mcp.md)) |
| `mcp.allow_run` | `false` | Allow `caliper_run_benchmark` tool calls |
| `mcp.allow_profile` | `false` | Allow `caliper_profile` tool calls |
| `mcp.max_output_bytes` | `65536` | Max response size before truncation marker |
| `mcp.tool_timeout_seconds` | `120` | Per-tool subprocess timeout in seconds |

## `safety` Load-Test Keys (Schema `1.7`)

Migrated automatically from `1.6` → `1.7`. See [load-testing.md](load-testing.md).

| Key | Default | Meaning |
| --- | --- | --- |
| `safety.load_test_allowed_hosts` | `[]` | Extra hostnames allowed beyond loopback (`127.0.0.1`, `::1`, `localhost`) |
| `safety.load_test_max_duration_seconds` | `60` | Hard max duration per load test (rejected if exceeded) |
| `safety.load_test_max_virtual_users` | `50` | Hard max virtual users / connections (rejected if exceeded) |
| `safety.load_test_max_request_rate` | `500` | Hard max requests/sec or spawn rate (rejected if exceeded) |
