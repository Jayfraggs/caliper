# CI Results (`v2/cleanup`)

- **Branch:** `v2/cleanup`
- **Commit:** `23db23f` (following `2666df7`, `03c6720`, and `8cac71b` on `v2/cleanup`)
- **Date:** `2026-12-22`
- **Lint and Static Checks Run:** https://github.com/Jayfraggs/caliper/actions/runs/51188749683 (`success` -> **PASS**)
- **Docs Site Run:** https://github.com/Jayfraggs/caliper/actions/runs/51188749546 (`success` -> **PASS**)
- **Action Smoke Test (G2) Run:** https://github.com/Jayfraggs/caliper/actions/runs/51188749697 (`success` -> **PASS**)
- **Self-Benchmark (G5) Run:** https://github.com/Jayfraggs/caliper/actions/runs/51188749480 (`success` -> **PASS**)
- **Tests Run:** https://github.com/Jayfraggs/caliper/actions/runs/51188749476 (`success` -> **PASS**, 10/10 jobs)

## GitHub Actions Jobs (`23db23f`)

| Workflow | Job (OS x Python) | Conclusion | Status | Run / Job URL |
| --- | --- | --- | --- | --- |
| Lint and Static Checks | `lint` (`ubuntu-latest`) | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749683/job/158102049279 |
| Docs Site | `build-docs` (`ubuntu-latest`) | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749546/job/158102048497 |
| Action Smoke Test (G2) | `Exercise composite action.yml and github-md summary` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749697/job/158102049359 |
| Self-Benchmark (G5) | `Artifact size budgets (deterministic)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749480/job/158102048024 |
| Self-Benchmark (G5) | `Timing self-benchmarks (warning only)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749480/job/158102048640 |
| Tests | `ubuntu-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049094 |
| Tests | `ubuntu-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049220 |
| Tests | `ubuntu-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102048926 |
| Tests | `ubuntu-latest / Python 3.11 (minimum dependencies)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102048358 |
| Tests | `macos-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049131 |
| Tests | `macos-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049446 |
| Tests | `macos-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049343 |
| Tests | `windows-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049232 |
| Tests | `windows-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102049407 |
| Tests | `windows-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51188749476/job/158102048943 |

### Failures Caught on `v2/cleanup` & Fixed

1. First push (`3a87fb0`, `Tests` https://github.com/Jayfraggs/caliper/actions/runs/51121741791), fixed in `29ae8ad`:
   - POSIX `flock` inode-unlink race in `src/caliper/storage/locking.py`.
   - Typer `0.12.5` `Literal["project", "user"]` rejection in `src/caliper/cli/skill.py`.
   - Windows `Path("/etc/passwd").is_absolute()` behavior in `src/caliper/benchmarking/size_adapter.py`.
   - Optional `build` import in `test_wheel_bundles_skill_files`.
2. Backlog pass (`03c6720`, `Tests` https://github.com/Jayfraggs/caliper/actions/runs/51187106105), fixed in `8cac71b`:
   - `test_leakcheck_max_rss_bytes_ceiling_kills_process` relied on Linux `/proc/<pid>/statm` on macOS/Windows. Guarded with `@pytest.mark.skipif` and added cross-platform mocked ceiling test `test_leakcheck_max_rss_bytes_ceiling_mocked`.
   - Added bounded `PermissionError` retry to `os.replace` in `src/caliper/storage/chain.py:write_json_atomic`.
3. `8cac71b` (`Tests` https://github.com/Jayfraggs/caliper/actions/runs/51187885395, 9/10 passed), fixed in `23db23f`:
   - `windows-latest / Python 3.11` failed in `tests/test_interleaved_ab_t4.py::test_cli_benchmark_ab_worktree_and_no_git` with `PermissionError(13, 'Permission denied')` because `snapshot_worktree` copied `.caliper/cache/run.lock` while `ab_lock` held an exclusive mandatory Windows lock when `.caliper/.gitignore` was absent. Fixed by excluding `.caliper` and `.git` in `src/caliper/benchmarking/ab.py:snapshot_worktree`.

## Local & Empirical Test Results (`Linux devbox 6.18.65 x86_64`, Python `3.12.16`)

| Suite / Check | Result | Notes |
| --- | --- | --- |
| Targeted fix verification (`23db23f`) | `12 passed` (7.12s) | `tests/test_interleaved_ab_t4.py`, `tests/test_backlog_wiring.py` |
| `ruff format --check` / `ruff check .` | PASS | `156 files already formatted`, `All checks passed!` |
| `mypy --strict src` | PASS | `0 issues found in 121 source files` |
| `scripts/check_repo_docs.py` (`03c6720`) | PASS | `4/4` (`119` Markdown files checked) |
| `scripts/check_identity.py` (`03c6720`) | PASS | `0` forbidden hits (`1` warning in `SOURCES-AND-INTEGRATION.md`) |
| `skills/caliper/tests/validate_package.py` (`03c6720`) | PASS | `29/29` static checks |
| `md2site build docs --config md2site.config.json --strict` (`03c6720`) | PASS | `83 pages, 0 errors, 0 warnings` |
| G5 lazy-import CLI startup speedup (`03c6720`) | MEASURED | `import caliper.cli`: `1060.7 ms` -> `110.8 ms` (9.6x); `caliper --version`: `719.0 ms` -> `158.0 ms` median; `caliper --help`: `869.8 ms` -> `298.1 ms` median |
| Windows `ctypes` process metrics (T2) | PASS (CI) | `build_process_metrics_from_windows_values` & `collect_windows_process_metrics` exercised across `windows-latest` Python 3.11, 3.12, 3.13 |
| G1 live MCP extra (`mcp>=2.0.0`, temp venv) | PASS | `15 passed` in `2.38s` (incl. `test_mcp_in_process_client_if_installed`) |
| L1 live Node tools (`node v22.23.5`) | PASS | `node-heap-prof` & native TS stripping verified live |
| L2 live Java tool (`openjdk 21.0.13.0.3`) | PASS | `jfr` recording + `jfr print --json` verified live |
| L3 live Go tools (`go1.24.3`) | PASS | `go-test-bench` (`-json` chunk reassembly fix) & `go-pprof` verified live |
| T1 live machine calibration | PASS | `cal-01a29ce8428527867d03` (`label=quiet`, CV `2.29%`, A/A p95 `1.9252%`, MDE `4.0%`) |
| T2 grandchild RSS & 200-run overhead | MEASURED | 80 MiB grandchild -> `91,226,112 B` (`87.00 MiB`); overhead delta `-5.41 ms/run` |
| T4 linear-drift simulation (50 trials) | MEASURED | Paired `2/50` (`4%`) vs sequential unpaired `50/50` (`100%`) false alarms |
| T5 50,000-event hash-chain benchmark | MEASURED | Write `1.50s`, streaming verify `1.53s` |

## Not Run / Fixture-Tested Only

| Item | Status | Reason |
| --- | --- | --- |
| `autocannon`, `k6`, `locust`, `benchmark.js` (G4/L1) | NOT RUN (fixture-tested) | Binaries not installed in VM or default CI runners; not installed globally without approval |
| `scalene 2.4.0`, `memray 1.21.0`, `py-spy 0.4.4`, `pytest-benchmark 5.3.1`, `pyperf 2.11.0` (L1) | **PASS (live run)** | Verified in temp venv + `.venv`; caught/fixed `scalene run -o` CLI & `memray` `top_allocations_by_size` key |
| `jmh 1.37`, `benchmarkdotnet 0.15.8`, `dotnet-trace 11.0.756701` (L2) | **PASS (live run)** | Verified on OpenJDK 21 & .NET 10; caught/fixed `dotnet-trace` `.nettrace` output filename & evented Speedscope self-time |
| `google-benchmark 1.8.3`, `valgrind-3.22.0` (L3) | **PASS (live run)** | Verified via `libbenchmark-dev` & `valgrind --tool=callgrind`; caught/fixed Callgrind `fn=(id)` symbol resolution |
| `criterion 0.5.1` (L4) | **PASS (live run)** | Verified via `cargo bench --bench my_bench` (10 real samples parsed) |
| `samply 0.13.1` (L4) | BLOCKED (`perf_event_paranoid=2`) | Installed & invoked; kernel restricts non-root sampling (`perf_event_paranoid=2`; host sysctl not modified) |
| `cargo-flamegraph` (L4), `perf` (L3) | NOT RUN (fixture-tested) | Not installed (`cargo install` used `cargo-flamegraph` instead of crate `flamegraph`); `perf` unavailable & blocked by `perf_event_paranoid=2` |
| Config schema `1.8` (`analysis.power`, `calibration.*`, `status.stale_baseline_days`) | DEFERRED | Kept schema at `1.7` to avoid churn across 12 schema-version tests |

## Previous Baselines

- **`v2/cleanup` (`29ae8ad`):** `Tests` https://github.com/Jayfraggs/caliper/actions/runs/51122795581 (`success`, 10/10 jobs), `Lint` https://github.com/Jayfraggs/caliper/actions/runs/51122795429 (`success`), `Docs` https://github.com/Jayfraggs/caliper/actions/runs/51122795681 (`success`), `Action Smoke Test` https://github.com/Jayfraggs/caliper/actions/runs/51122795425 (`success`), `Self-Benchmark` https://github.com/Jayfraggs/caliper/actions/runs/51122795689 (`success`).
- **`v2/p9b` (`3c93c6e`):** `Lint` https://github.com/Jayfraggs/caliper/actions/runs/50610564380 (`success`), `Tests` https://github.com/Jayfraggs/caliper/actions/runs/50610564372 (`success`, 10/10 jobs).
