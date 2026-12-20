# Caliper Security Model

Caliper is a **local-first** performance engineering toolkit. It makes no outbound network calls, sends no telemetry, and requires no accounts or cloud services.

## 1. Command Execution Boundaries

- All subprocess execution goes through a single central service: `caliper.execution.runner.CommandRunner` (enforced by `tests/test_execution_and_safety.py::test_only_execution_runner_imports_subprocess`).
- Subprocesses are invoked with **argument arrays only** (`shell=False`), explicit timeouts, output byte caps, and process-tree cleanup on timeout or cancellation.
- `cwd` must stay within the configured project root; paths outside the project root are rejected.
- `caliper inspect` is strictly static and **never executes project code**.

## 2. Safety Tiers & Refusals

- **GREEN:** read-only inspection, approved local tests/benchmarks, report generation.
- **AMBER:** modifying dependencies, substantial caching/algorithmic changes, network access — requires explicit approval (`--token` or interactive confirmation); non-interactive defaults to deny.
- **RED:** production targets, destructive operations — denied by default (`ExitCode.SAFETY_BLOCKED = 7`).
- `safety.auto_revert_failed_changes` is rejected if set to `true` (D-23).

## 3. Deserialization & Filesystem Safety

- **YAML:** parsed exclusively with `yaml.safe_load`.
- **XML:** `pom.xml` and `.csproj` reject `DOCTYPE`/`ENTITY` declarations (`UnsafeFileError`) to prevent XXE.
- **Paths & symlinks:** `FileIndex` refuses to follow symlinks and detects directory cycles, reporting skipped symlinks explicitly.
- **Storage:** atomic writes via temp file + replace, exclusive creation for immutable records (`baselines/`, `regressions/`), optional SQLite index rebuildable from canonical JSON/JSONL.

## 4. Secrets & `.caliper/` Data

- CLI execution records store **environment variable names only** (`env_keys_set`), never raw values.
- `redact_argv` redacts common secret patterns (`--token=...`, `API_KEY=...`) before recording.
- `.caliper/` stores local project config, definitions, raw samples, baselines, profiles, regression comparisons, experiments, reports, and history events. `.caliper/.gitignore` keeps raw data, profiles, caches, backups, and the optional SQLite index untracked by default.

## 5. No Telemetry / No Network Calls

- The core runtime dependencies (`typer`, `pydantic`, `pyyaml`) and `src/caliper/` perform no HTTP/socket/telemetry calls.
