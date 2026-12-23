# Bugs Found & Fixed (X10 Fix Loop)

Source triage: [`docs/proof/triage-before.md`](triage-before.md) (BEFORE run `51432478884`, `B = S = 609559b`).
All fixes were made strictly inside `src/caliper/`; `proof/` and `tests/proof/` remain frozen at `proof/suite-frozen` (`609559b`).

| ID | Severity | Scope | Root Cause | File(s) Changed | Status |
|---|---|---|---|---|---|
| `X2-1` | Medium | All OS, 8 langs | `benchmark validate --file bad.yaml` exited `5` (`VALIDATION_OR_CORRECTNESS_FAILURE`) instead of documented `2` (`INVALID_ARGS_OR_CONFIG`) | `src/caliper/cli/benchmark.py` | **FIXED** (keeps exit `5` for stored-run corruption) |
| `X3-1` | Medium | All OS | `AnalysisConfig.minimum_samples` used `Field(ge=1)` instead of documented `>= 2` | `src/caliper/config/schema.py` | **FIXED** |
| `X3-4` | Medium | All OS | `history.queries.query_events()` called `json.loads()` without catching `JSONDecodeError`, crashing on truncated JSONL tail lines | `src/caliper/history/queries.py` | **FIXED** |
| `X3-5` | **High** | POSIX | `FileLock.acquire()` unlinked an actively `flock`-held POSIX lock file when a dead PID remained inside, replacing the inode and allowing concurrent acquisition | `src/caliper/storage/locking.py` | **FIXED** (stale-PID unlink restricted to Windows; OS releases `flock` on process exit on POSIX) |
| `X3-6` | Medium | All OS | `ProfilingEngine.run_profile()` let `KeyError` propagate for unknown `--tool` (exit `1`) instead of `ProfilerUnavailableError` (exit `8`) | `src/caliper/profiling/engine.py` | **FIXED** |
| `X3-7` | **High** | Windows / `cp1252` | `emit_json()` used `ensure_ascii=False` and `history trends` printed Unicode sparkline `▁▂▃▄▅▆▇█`, crashing with `UnicodeEncodeError` on non-UTF-8 stdout | `src/caliper/cli/support.py`, `src/caliper/cli/history.py` | **FIXED** (`ensure_ascii=True` JSON fallback + ASCII `._-=+*#%` sparkline fallback) |
| `X4-1` | Medium | All OS | `init_cmd()` did not catch `OSError`/`PermissionError` on read-only parent directories, dumping a Python traceback | `src/caliper/cli/__init__.py` | **FIXED** |
| `X4-2` / `X5-4` | Medium | All OS | `benchmark new --name <invalid>` let Pydantic `ValidationError` crash with a raw traceback instead of clean exit `2` | `src/caliper/cli/benchmark.py` | **FIXED** (clean JSON/text exit `2`; non-ASCII slug rejection itself kept as intentional schema rule `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`) |
| `X5-1` | Medium | All OS | `benchmark new` did not catch `OSError`/`PermissionError` writing to read-only directories | `src/caliper/cli/benchmark.py` | **FIXED** |
| `X5-2` | **High** | All OS | `load_config`, `JsonStorage.read_json`, `JsonStorage.read_jsonl`, `verify_history_chain`, and checkpoint reads in `validate_cmd` did not catch `UnicodeDecodeError` | `src/caliper/config/loader.py`, `src/caliper/storage/json_storage.py`, `src/caliper/history/chain.py`, `src/caliper/cli/__init__.py` | **FIXED** |
| `X5-3` | **High** | All OS | `BenchmarkStore.validate_runs_and_baselines()` silently `continue`d when raw sample files were missing | `src/caliper/benchmarking/store.py` | **FIXED** |
| `X5-5` | Medium | Windows | Concurrent `baseline create` raced on `current.json` without a `FileLock`, causing `PermissionError` on `os.replace` | `src/caliper/benchmarking/store.py` | **FIXED** (`FileLock(bdir / "current.json.lock")` added around read/check/write) |

## Open Spec Gaps (Intentionally Not Changed in X10)

| ID | Class | Reason |
|---|---|---|
| `X3-2` | `SPEC_GAP` | `validate` rejects historical `1.0`–`1.6` configs without auto-migrating + backing up. Requires an explicit product decision on whether `validate` should mutate user configs on disk vs stay read-only. |
| `X3-3` | `SPEC_GAP` | `BenchmarkRun` uses `extra="forbid"`. In addition, modifying a stored summary JSON directly also triggers the SHA-256 tamper-evident history chain check in `validate`. Requires a spec decision before relaxing. |
