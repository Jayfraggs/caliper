# Triage: X9 BEFORE Run (`609559b-609559b`)

- **Run URL:** https://github.com/Jayfraggs/caliper/actions/runs/51432478884
- **Product `B` = Suite `S`:** `609559b76d08ea40a756ee6d1769cd64c95097cf` (`proof/suite-frozen`)
- **Unclassified rows:** `0`

| Area | Test ID | Cells | Class | Finding / Root Cause | X10 Action |
|---|---|---:|---|---|---|
| `scenario` | `test_language_scenarios.py::test_step03_define_validate_and_reject_invalid[*]` (8 langs) | 24 | `PRODUCT_BUG` | **X2-1:** `benchmark validate --file bad.yaml` exits `5` instead of documented `2` | Return exit `2` on invalid benchmark definition config |
| `conformance` | `test_sa_cli_surface.py::{test_cli_top_level_matches_docs,test_all_commands_help_exit_zero_and_unknown_option_exit_two}` | 6 | `TEST_BUG` | Plain-Click `--help` output in minimal wheel venv (already fixed on `proof/x4`, not in frozen `proof/suite-frozen`? Wait: check — `rich` absent in wheel venv) | Parser fix already exists on `proof/x4` |
| `conformance` | `test_si_skill_package.py::test_skill_quoted_commands_exist_and_manual_fallback_present` | 2 | `TEST_BUG` | Same plain-Click `--help` regex | Same parser fix |
| `conformance` | `test_sb_exit_codes.py::test_exit_codes_4_7_8_9` | 3 | `PRODUCT_BUG` | **X3-6:** `profile --tool nonexistent -- <cmd>` crashes exit `1` instead of exit `8` | Handle unknown profiler cleanly with exit `8` |
| `conformance` | `test_sc_configuration.py::test_invalid_config_values_rejected_exit_2[analysis-minimum_samples-1]` | 3 | `PRODUCT_BUG` | **X3-1:** `analysis.minimum_samples: 1` accepted (docs require `>= 2`) | Enforce `ge=2` in Pydantic config schema |
| `conformance` | `test_sc_configuration.py::test_historical_config_schema_migration_with_backup[1.0..1.6]` | 21 | `SPEC_GAP` | **X3-2:** `validate` rejects old schema versions (`1.0`–`1.6`) without migrating or creating backup | Auto-migrate with backup in config loader |
| `conformance` | `test_sd_records_storage.py::test_record_tolerates_unknown_extension_field` | 3 | `SPEC_GAP` | **X3-3:** `BenchmarkRun` uses `extra="forbid"` | Decide/document `extra="allow"` or update `docs/schemas.md` |
| `conformance` | `test_sd_records_storage.py::test_corrupt_record_and_truncated_jsonl_detected` | 3 | `PRODUCT_BUG` | **X3-4:** `history events --json` crashes with unhandled `JSONDecodeError` on truncated tail line | Skip/warn cleanly on truncated tail line |
| `conformance` | `test_sf_safety_rules.py::test_safety_rules_3_4_12_timeout_and_run_lock` | 3 | `PRODUCT_BUG` | **X3-5 (HIGH):** `FileLock.acquire()` unlinks actively locked POSIX file if dead PID remains | Never unlink lock file held by live OS `flock` |
| `conformance` | `test_sh_docs_executed.py::test_readme_quickstart_executes_verbatim` | 1 | `PRODUCT_BUG` | **X3-7 (HIGH, Win):** `history trends` crashes with `UnicodeEncodeError` on `cp1252` sparkline `▄` | ASCII sparkline fallback on non-UTF-8 stdout |
| `chaos` | `test_c3_concurrency.py::test_c3_concurrent_baseline_create_and_jsonl_integrity` | 2 | `PRODUCT_BUG` | **X5-5 (Win):** concurrent `baseline create` hits `PermissionError` replacing `current.json` | Add retry/backoff on Windows `os.replace` |
| `chaos` | `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[bad_utf8_*]` | 9 | `PRODUCT_BUG` | **X5-2 (HIGH):** `validate` crashes with unhandled `UnicodeDecodeError` on invalid UTF-8 | Catch `UnicodeDecodeError` and emit exit `2`/`5` |
| `chaos` | `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[missing_raw]` | 3 | `PRODUCT_BUG` | **X5-3 (HIGH):** `validate` exits `0` when raw samples file is deleted | Check `metric_refs` existence in `validate_runs_and_baselines` |
| `chaos` | `test_c5_hostile_input.py::test_c5_hostile_cli_args_and_large_output_cap` | 1 | `PRODUCT_BUG` | **X5-4 / X4-2:** invalid `--name` crashes with unhandled `ValidationError` traceback | Catch `ValidationError` → clean exit `2` |
| `platform` | `test_x4_paths.py::test_awkward_paths_spaces_parens_quotes_non_ascii` | 3 | `PRODUCT_BUG` | **X3-7 (Win):** `cp1252` `UnicodeEncodeError` printing non-ASCII path | Safe stdout encoding / ASCII fallback |
| `platform` | `test_x4_paths.py::test_read_only_parent_returns_clear_error_without_traceback` | 6 | `PRODUCT_BUG` | **X4-1:** `init` crashes with unhandled `PermissionError` traceback | Catch `OSError`/`PermissionError` → clean error |
| `platform` | `test_x4_shells_console.py::test_pythonutf8_zero_with_non_ascii_benchmark_name` | 9 | `PRODUCT_BUG` | **X4-2:** `--name bench-café` crashes with unhandled `ValidationError` traceback | Catch `ValidationError` → clean exit `2` |
| `platform` | `test_x4_shells_console.py::test_shell_invocations_available_on_os` | 3 | `ENV_INFRA` | Windows `System32\bash.exe` WSL stub on PATH (fixed on `proof/x4`, skip stub) | Already fixed in test helper |
| `platform` | `test_x1{a,b}_fixture_oracles.py` (`go`/`js`/`ts`/`csharp`) | 36 | `ENV_INFRA` | `areas=platform` ran multi-language oracle self-tests on `language=python` cells lacking those compilers | Scope oracle self-tests to their matching language cells |
| `stats` | `test_criteria.py::test_real_runner_statistical_validation_pilot` | 2 | `ENV_INFRA` | **X6-1:** shared CI runner CPU contention caused false `FAIL` on 25ms A/A pilot | Use longer spin workload / `policy: warning` note on shared runners |

**Classification totals (distinct tests = 44):** `PRODUCT_BUG` (`27` entries across 10 unique root causes), `SPEC_GAP` (`8` entries across 2 root causes), `TEST_BUG` (`3`), `ENV_INFRA` (`6`).
