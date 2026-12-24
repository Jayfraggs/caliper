# CLI Reference

## Global Options

- `--version` — Show Caliper version and exit.
- `--project PATH` / `--root PATH` — Project root directory (default: `.`).
- `-v` / `--verbose` — Increase logging verbosity (repeatable).
- `-q` / `--quiet` — Suppress non-error output.
- `--help` — Show help and exit.

JSON output on supported commands uses a versioned envelope: `{"schema": "caliper.cli/1", "command": "...", ...}`.

## Commands

### `caliper init`

Initialize `.caliper/` in the project root (`config.yaml`, `project.json`, `.gitignore`, and subdirectories).

- `--dry-run` — Preview actions without writing files.
- `--force` — Back up existing `config.yaml` to `.caliper/backups/` and overwrite.
- `--json` — Emit JSON output.

Refuses to overwrite an existing `config.yaml` without `--force` (exit code `2`).

### `caliper validate`

Validate `.caliper/config.yaml` and all stored JSON/JSONL files under `.caliper/`, reporting all discovered problems.

- `--checkpoint PATH` — Verify history hash-chain integrity against a sealed checkpoint file.
- `--json` — Emit JSON output.

Exits `2` on configuration errors and `5` on stored data or chain validation errors. Read-only: never modifies `.caliper/config.yaml`.

### `caliper migrate`

Explicitly migrate `.caliper/config.yaml` from historical schema versions (`1.0`–`1.6`) to the current schema version (`1.7`), saving a timestamped backup under `.caliper/backups/`.

- `--dry-run` — Preview migration steps without modifying `config.yaml`.
- `--json` — Emit JSON output.

Idempotent when already at the current schema version. Exits `2` if missing or unmigratable.

### `caliper doctor`

Check Python version, runtime dependency minimums, project write permissions, temp-dir atomic replace, file locking, `PATH`, `git` presence, `platform.target` alignment, and registered tool capabilities.

- `--json` — Emit JSON output.

Missing optional tools (such as `git`) are reported as `unavailable` and do not fail `doctor`.

### `caliper inspect`

Inspect a project statically without executing any project code (`caliper.inspect/1` JSON schema). Read-only by default.

- `--deep` — Scan source imports statically to upgrade `declared` findings to `observed`.
- `--save` — Persist `.caliper/project.json` through `JsonStorage`.
- `--project PATH` / `--root PATH` — Project root to inspect.
- `--json` — Emit JSON output.

### `caliper integrations`

List registered profiler and benchmark integrations with their seven-state capability status (`available`, `unavailable`, `unsupported_platform`, `missing_dependency`, `incompatible_version`, `execution_failed`, `results_unsupported`).

- `--json` — Emit JSON output.

### `caliper benchmark`

Run benchmarks (`caliper benchmark --suite core` or `caliper benchmark --name <name>`, with `caliper benchmark run` as an explicit alias).

- `--list`, `--name`, `--suite`, `--file`, `--iterations`, `--warmup`, `--baseline`, `--save-baseline`, `--report`, `--dry-run`, `--timeout`, `--json`
- Subcommands: `caliper benchmark new`, `caliper benchmark validate [--file PATH]`, `caliper benchmark runs`, `caliper benchmark show`, `caliper benchmark compare`, `caliper benchmark adapters`, `caliper benchmark ab`, `caliper benchmark leakcheck`
- Benchmark names are ASCII-only (`^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`); invalid or non-ASCII names exit `2`.

### `caliper baseline`

Manage immutable baselines (`caliper.benchmark/1`).

- `caliper baseline create RUN_ID [--label NAME] [--replace] [--json]`
- `caliper baseline list [--name NAME] [--label NAME] [--json]`
- `caliper baseline show BENCHMARK_NAME [--label NAME] [--json]`

### `caliper profile`

Profile CPU, memory, or allocations (`caliper.profile/1`), preserving original profiler output and disclosing overhead.

- `--target PATH`, `--benchmark NAME`, `--tool NAME` (alias: `--adapter NAME`), `--mode MODE`, `--timeout SEC`, `--output DIR`, `--for-run RUN_ID`, `--baseline-run RUN_ID`, `--candidate-run RUN_ID`, `--top N`, `--min-share-change X`, `--list-tools`, `--capabilities`, `--latest`, `--dry-run`, `--json`
- Diff mode: `caliper profile diff <prof-a> <prof-b>` or `--baseline-run <run-a> --candidate-run <run-b>`.
- Directory targets without an explicit command (e.g. `caliper profile --target src/`) print a safe plan without executing code.
- Unsupported mode for an available profiler exits `2`; missing/unavailable profiler exits `8`.

### `caliper compare`

Compare a candidate benchmark run against a baseline run, baseline ID, label, or `latest` (`caliper.regression/1`).

- `--baseline ID` (required), `--candidate ID` (required), `--benchmark NAME`, `--metric NAME`, `--budget PATH`, `--policy warning|fail|strict`, `--no-save`, `--json`

### `caliper regression`

Evaluate stored runs against current baselines (`caliper.regression/1`). Never runs benchmarks unless `--run` is passed.

- `--suite NAME`, `--benchmark NAME`, `--all`, `--policy warning|fail|strict`, `--strict`, `--budget PATH`, `--run`, `--no-save`, `--json`
- Human output maps `environment_comparability` values: `identical` → `Equivalent`, `compatible` → `Comparable with warnings`, `different` → `Materially different`, `unknown` → `Unknown`.

### `caliper calibrate` & `caliper budget suggest`

Measure host noise floor and minimum detectable effect (MDE) from A/A pairs (see [calibration.md](calibration.md)).

- `caliper calibrate --machine [--pairs K] [--json]`
- `caliper budget suggest --benchmark NAME [--write]`

### `caliper optimise`

Guided optimisation experiment lifecycle (`caliper.optimise/1`). Bare `caliper optimise` shows active experiments and allowed next states.

- Subcommands: `start`, `status`/`list`, `show`, `baseline`, `hypothesis`, `propose`, `approve`, `deny`, `record-change`, `check`, `candidate`, `compare`, `decide`, `abort`
- Mutating subcommands support `--dry-run` and `--json`.

### `caliper history`

Query canonical JSON/JSONL performance history, trends, retention, integrity chain, and optional SQLite index (`caliper.history/1`).

- Subcommands: `runs`, `baselines`, `experiments`, `profiles`, `regressions`, `events [--verify]`, `seal`, `env-diff`, `trends`, `prune` (dry-run by default), `reindex`

### `caliper report`

Generate deterministic Markdown and JSON reports with verifiable evidence links (`caliper.report/1`).

- `--kind run|comparison|experiment|profile|summary`, `--id ID`, `--baseline ID`, `--latest`, `--format markdown|json|github-md|both`, `--output DIR`, `--json`

### `caliper explain` & `caliper status`

Read-only deterministic explanation and health overview (see [explain-and-status.md](explain-and-status.md)).

- `caliper explain [ID|latest] [--benchmark NAME] [--exit-code N] [--json]`
- `caliper status [--strict] [--stale-baseline-days N] [--json]`

### `caliper review`

Read-only evidence-backed performance review of a Git diff (see [diff-review.md](diff-review.md)).

- `caliper review [--base REF] [--head REF|WORKTREE] [--fail-on-risk red] [--json]`

### `caliper mcp`

Run the optional stdio Model Context Protocol server (requires `pip install 'caliper-perf[mcp]'`; exits `8` if missing). See [mcp.md](mcp.md).

- `caliper mcp serve` — Start the stdio MCP server bound to `--project PATH`.

### `caliper skill`

Install, inspect, and uninstall the bundled Caliper Agent Skill (see [skill-installation.md](skill-installation.md)).

- `caliper skill list [--json]`
- `caliper skill install [--agent NAME] [--scope project|user] [--path DIR] [--link] [--dry-run] [--force] [--json]`
- `caliper skill status [--agent NAME] [--scope project|user] [--path DIR] [--json]`
- `caliper skill uninstall [--agent NAME] [--scope project|user] [--path DIR] [--dry-run] [--json]`

## Exit Codes

| Code | Name | Meaning |
|---|---|---|
| `0` | `SUCCESS` | Success |
| `1` | `GENERAL_FAILURE` | General failure |
| `2` | `INVALID_ARGS_OR_CONFIG` | Invalid arguments or configuration |
| `3` | `EXECUTION_FAILURE` | Benchmark or profiling execution failure (`failed`, `timed_out`, `interrupted`) |
| `4` | `REGRESSION_DETECTED` | Performance regression detected |
| `5` | `VALIDATION_OR_CORRECTNESS_FAILURE` | Validation or correctness failure |
| `6` | `INCONCLUSIVE` | Inconclusive result under strict policy, or `insufficient_samples` |
| `7` | `SAFETY_BLOCKED` | Blocked by safety policy |
| `8` | `TOOL_UNAVAILABLE` | Required tool or integration is unavailable |
| `9` | `RUN_LOCK_HELD` | Another Caliper run holds the run lock |
