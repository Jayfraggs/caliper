# Findings Recorded During Proof Suite Build (X2–X8)

Per proof-pack rules (X2 §4), product bugs or contract discrepancies discovered while building the proof suite are **recorded here, not fixed** (fixes happen in X10).

## X2 Findings

### Finding X2-1: `caliper benchmark validate --file <invalid.yaml>` exits `5` instead of `2`
- **Test ID:** `tests/proof/scenario/test_language_scenarios.py::test_step03_define_validate_and_reject_invalid[<lang>]`
- **Observed:** `caliper --project <dir> benchmark validate --file bad.yaml --json` returned exit code `5` (`VALIDATION_OR_CORRECTNESS_FAILURE`) with JSON `"ok": false` and clear Pydantic validation error (`command: List should have at least 1 item`).
- **Expected by X2:** exit code `2` (`INVALID_ARGS_OR_CONFIG`).
- **Notes:** `docs/cli-reference.md` documents `2` for invalid arguments/config and `5` for validation/correctness failure. Clarify whether `benchmark validate` should keep `5` or return `2` on invalid benchmark definition YAML in X10.
- **Test action:** Assertion kept at `exit_code == 2` (not weakened).

### Note X2-N1 (informational): `caliper report --json` includes wall-clock `generated_at`
- **Test ID:** `tests/proof/scenario/test_language_scenarios.py::test_step16_17_reports_and_history[<lang>]`
- **Observed:** Two consecutive `caliper report --json` calls produce byte-identical output except for the `generated_at` timestamp field.
- **Test action:** The test strips `generated_at` recursively before checking determinism; recorded here so X3/X10 can decide whether to expose a deterministic-timestamp flag or document `generated_at` explicitly as the only varying field.

### Fixture Fix X2-F1 (verified in CI `51313144250`): Windows MSVC `NOMINMAX` in `fixtures/proof/cpp/main.cpp`
- **Observed in X2 CI (`51310929385`):** `windows-x64--cpp--py3.12` failed to compile with `error C2589: '(': illegal token on right side of '::'` at `std::max(...)` because `<windows.h>` defines `max`/`min` macros.
- **Action:** Added `#ifndef NOMINMAX / #define NOMINMAX / #endif` before `#include <windows.h>` in `fixtures/proof/cpp/main.cpp`. Verified on CI run `51313144250`: `windows-x64--cpp--py3.12` now passes `10/13` (+1 expected-unsupported, +1 not-applicable, only X2-1 failing) — ALL `24/24` X2 scenario cells are consistent!

## X3 Findings

### Finding X3-1: `analysis.minimum_samples: 1` accepted by `caliper validate`
- **Test ID:** `tests/proof/conformance/test_sc_configuration.py::test_invalid_config_values_rejected_exit_2[analysis-minimum_samples-1]`
- **Observed:** `docs/configuration.md` documents `analysis.minimum_samples` as `integer >= 2`, but `caliper validate --json` returned exit `0` (`ok: true`) for value `1`.
- **Test action:** Assertion kept at `exit_code == 2` (not weakened).

### Finding X3-2: `caliper validate` does not auto-migrate historical config schemas (`1.0`–`1.6`)
- **Test ID:** `tests/proof/conformance/test_sc_configuration.py::test_historical_config_schema_migration_with_backup[1.0..1.6]`
- **Observed:** Copying archived `1.0`–`1.6` configs into `.caliper/config.yaml` and running `caliper validate --json` fails with exit `2` (`schema_version: Input should be '1.7'`, `x_custom_legacy_marker: unknown configuration key`). No migration backup is written.
- **Test action:** Assertions kept failing honestly for X10 (`migrate` command or auto-migrate on load + backup).

### Finding X3-3: `BenchmarkRun` rejects unknown extension fields (`extra="forbid"`)
- **Test ID:** `tests/proof/conformance/test_sd_records_storage.py::test_record_tolerates_unknown_extension_field`
- **Observed:** Adding `x_future_extension_field` to a stored run summary fails `caliper validate --json` with exit `5` (`Extra inputs are not permitted`, plus hash-chain mismatch).
- **Test action:** Isolated into its own test (kept failing) so raw-sample tamper recomputation is verified independently.

### Finding X3-4: `caliper history events --json` crashes with unhandled `JSONDecodeError` on truncated tail line
- **Test ID:** `tests/proof/conformance/test_sd_records_storage.py::test_corrupt_record_and_truncated_jsonl_detected`
- **Observed:** Appending a truncated JSON line to `.caliper/history/events.jsonl` causes `caliper history events --json` (`src/caliper/history/queries.py:173`) to crash with exit `1` and an unhandled traceback.
- **Test action:** Assertion kept at `exit_code == 0` (not weakened).

### Finding X3-5 (HIGH): `FileLock.acquire()` unlinks actively locked file on POSIX if stale dead PID remains
- **Test ID:** `tests/proof/conformance/test_sf_safety_rules.py::test_safety_rules_3_4_12_timeout_and_run_lock`
- **Observed:** In `src/caliper/storage/locking.py:134-143`, when `flock(LOCK_EX | LOCK_NB)` fails (meaning a **live** process holds the OS lock on POSIX), `FileLock.acquire()` reads the file's stale dead PID and calls `lock_path.unlink()`, replacing the inode and allowing a second concurrent run to acquire the lock!
- **Test action:** Assertion kept at `exit_code == 9` (not weakened).

### Finding X3-6: `caliper profile --tool <nonexistent> -- <cmd>` crashes with exit `1` instead of exit `8`
- **Test ID:** `tests/proof/conformance/test_sb_exit_codes.py::test_exit_codes_4_7_8_9`
- **Observed:** Passing an unknown profiler name crashes with an unhandled traceback (exit `1`) at `src/caliper/cli/profile.py:372` instead of returning documented exit `8` (`TOOL_UNAVAILABLE`). Also `--target <dir>` prints the directory plan (exit `0`) without validating `--tool`.
- **Test action:** Assertion kept at `exit_code == 8` (not weakened).

### Finding X3-7 (HIGH, Windows): `caliper history trends` crashes with `UnicodeEncodeError` on cp1252
- **Test ID:** `tests/proof/conformance/test_sh_docs_executed.py::test_readme_quickstart_executes_verbatim` (`windows-x64--python--py3.12`, CI run `51313144250`)
- **Observed:** On Windows non-UTF-8 console encoding (`cp1252`), `caliper history trends --benchmark smoke` emits Unicode block sparkline character `\u2584` (`▄`) and crashes with `UnicodeEncodeError: 'charmap' codec can't encode character '\u2584'`.
- **Test action:** Assertion kept failing honestly for X10 (ASCII sparkline fallback or safe stdout encoding).

### Note X3-N1 (informational): `docs/schemas.md` lists `change_percent`, CLI emits `worsening_pct`
- **Observed:** `caliper compare --json` returns `results[0].worsening_pct` (and `interval.point_pct`), while `docs/schemas.md` line 50 documents `change_percent`.
- **Test action:** Updated S-E determinism test to compare `worsening_pct`; logged here for X10 doc/schema alignment.

## X4 Findings

### Finding X4-1: `caliper init` crashes with unhandled `PermissionError` traceback on read-only directory
- **Test ID:** `tests/proof/platform/test_x4_paths.py::test_read_only_parent_returns_clear_error_without_traceback`
- **Observed:** Running `caliper --project <ro_dir> init --json` raises an unhandled `PermissionError` traceback at `src/caliper/cli/__init__.py:275` (exit `1`) instead of printing a clean error message.
- **Test action:** Assertion (`"Traceback" not in r.combined`) kept failing honestly for X10.

### Finding X4-2: `caliper benchmark new --name <non-ASCII>` crashes with unhandled `ValidationError` traceback
- **Test ID:** `tests/proof/platform/test_x4_shells_console.py::test_pythonutf8_zero_with_non_ascii_benchmark_name`
- **Observed:** Passing `--name bench-café` crashes at `src/caliper/cli/benchmark.py:373` with an unhandled Pydantic `ValidationError` (`string_pattern_mismatch` against `^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$`, exit `1`) instead of either supporting UTF-8 names or returning a clean exit `2` validation error.
- **Test action:** Assertion kept failing honestly for X10.

## X5 Findings

### Finding X5-1: `caliper benchmark new` crashes with unhandled `PermissionError` traceback on read-only subdir
- **Test ID:** `tests/proof/chaos/test_c2_filesystem.py::test_c2_readonly_caliper_subdir_fails_without_traceback`
- **Observed:** When `.caliper/benchmarks/definitions` is `0555`, `caliper benchmark new` crashes with an unhandled `PermissionError` traceback instead of printing a clean error.
- **Test action:** Assertion kept failing honestly for X10.

### Finding X5-2 (HIGH): `caliper validate --json` crashes with unhandled `UnicodeDecodeError` on invalid UTF-8
- **Test IDs:** `tests/proof/chaos/test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[bad_utf8_summary|bad_utf8_config|bad_utf8_events]`
- **Observed:** Invalid UTF-8 bytes (`0xff 0xfe`) in a run summary JSON, `config.yaml`, or `history/events.jsonl` cause `caliper validate --json` to crash with exit `1` and an unhandled `UnicodeDecodeError` traceback instead of reporting corruption cleanly (exit `2`/`5`).
- **Test action:** Assertions kept failing honestly for X10.

### Finding X5-3 (HIGH): `caliper validate --json` reports `ok: true` when raw samples file is deleted
- **Test ID:** `tests/proof/chaos/test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[missing_raw]`
- **Observed:** Deleting `benchmarks/raw/<run_id>/duration_ms.json` while keeping the summary causes `caliper validate --json` to exit `0` instead of reporting the missing referenced raw sample file (exit `5`).
- **Test action:** Assertion kept failing honestly for X10.

### Finding X5-4 (same root cause as X4-2): `caliper benchmark new --name -leading-dash` crashes with `ValidationError` traceback
- **Test ID:** `tests/proof/chaos/test_c5_hostile_input.py::test_c5_hostile_cli_args_and_large_output_cap`
- **Observed:** Same unhandled Pydantic `ValidationError` at `src/caliper/cli/benchmark.py:373` as X4-2.
- **Test action:** Assertion kept failing honestly for X10.

### Finding X5-5 (Windows): concurrent `caliper baseline create` crashes with `PermissionError` on `current.json`
- **Test ID:** `tests/proof/chaos/test_c3_concurrency.py::test_c3_concurrent_baseline_create_and_jsonl_integrity` (`windows-x64--python--py3.12`, CI run `51385857166`)
- **Observed:** Under 5-way concurrent `baseline create --label race` on Windows, atomic replace of `.caliper/baselines/conc/current.json` hits `PermissionError` without retry/backoff.
- **Test action:** Assertion kept failing honestly for X10.

## X6 Findings

### Finding X6-1 (Ubuntu shared CI): pilot A/A generous budget (`10%/25%`) emitted false `FAIL`
- **Test ID:** `tests/proof/stats/test_criteria.py::test_real_runner_statistical_validation_pilot` (`ubuntu-x64--python--py3.12`, CI run `51402106779`)
- **Observed:** On shared `ubuntu-24.04` runner with a 25ms workload, one A/A candidate under generous budget (`10% warn / 25% fail`) hit `FAIL`, whereas macOS and Windows passed 100%.
- **Test action:** Assertion kept failing honestly; illustrates why `docs/regression-detection.md` recommends `policy: warning` on shared CI runners and longer spin workloads / full `n=100` trials for statistical power.


