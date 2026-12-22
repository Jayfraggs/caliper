# CI Results (`v2/cleanup`)

- **Branch:** `v2/cleanup`
- **Commit:** `29ae8ad` (following `3a87fb0` initial push which caught 4 CI failures — see below)
- **Date:** `2026-12-22`
- **Lint and Static Checks Run:** https://github.com/Jayfraggs/caliper/actions/runs/51122795429 (`success` -> **PASS**)
- **Docs Site Run:** https://github.com/Jayfraggs/caliper/actions/runs/51122795681 (`success` -> **PASS**)
- **Action Smoke Test (G2) Run:** https://github.com/Jayfraggs/caliper/actions/runs/51122795425 (`success` -> **PASS**)
- **Self-Benchmark (G5) Run:** https://github.com/Jayfraggs/caliper/actions/runs/51122795689 (`success` -> **PASS**)
- **Tests Run:** https://github.com/Jayfraggs/caliper/actions/runs/51122795581 (`success` -> **PASS**)

## GitHub Actions Jobs (`29ae8ad`)

| Workflow | Job (OS x Python) | Conclusion | Status | Run / Job URL |
| --- | --- | --- | --- | --- |
| Lint and Static Checks | `lint` (`ubuntu-latest`) | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795429/job/157872589021 |
| Docs Site | `build-docs` (`ubuntu-latest`) | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795681/job/157872588222 |
| Action Smoke Test (G2) | `Exercise composite action.yml and github-md summary` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795425/job/157872588281 |
| Self-Benchmark (G5) | `Artifact size budgets (deterministic)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795689/job/157872589275 |
| Self-Benchmark (G5) | `Timing self-benchmarks (warning only)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795689/job/157872588683 |
| Tests | `ubuntu-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589399 |
| Tests | `ubuntu-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589418 |
| Tests | `ubuntu-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589259 |
| Tests | `ubuntu-latest / Python 3.11 (minimum dependencies)` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872588329 |
| Tests | `macos-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589540 |
| Tests | `macos-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589798 |
| Tests | `macos-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589283 |
| Tests | `windows-latest / Python 3.11` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872589195 |
| Tests | `windows-latest / Python 3.12` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872588974 |
| Tests | `windows-latest / Python 3.13` | `success` | PASS | https://github.com/Jayfraggs/caliper/actions/runs/51122795581/job/157872588947 |

### Failures Caught on First `v2/cleanup` Push (`3a87fb0`) & Fixed in `29ae8ad`

First push run: `Tests` https://github.com/Jayfraggs/caliper/actions/runs/51121741791 (`failure`; the other 4 workflows passed). Fixed in `29ae8ad`:

1. `ubuntu-latest / Python 3.13` & `macos-latest / Python 3.12`: POSIX `flock` inode-unlink race in `src/caliper/storage/locking.py` (`release()` unlinked the lockfile). Fixed by verifying `st_ino` after acquire and not unlinking in `release()`.
2. `ubuntu-latest / Python 3.11 (minimum dependencies)`: Typer `0.12.5` rejected `Literal["project", "user"]` option annotations in `src/caliper/cli/skill.py`. Fixed by using `str` with runtime validation.
3. `windows-latest / Python 3.11–3.13`: `Path("/etc/passwd").is_absolute()` is `False` on Windows, causing `NotImplementedError` in `measure_artifact_glob`. Fixed by also rejecting leading `/` and `\` in `src/caliper/benchmarking/size_adapter.py`.
4. `ubuntu-latest / Python 3.11 (minimum dependencies)`: `test_wheel_bundles_skill_files` required optional `build`. Fixed with `pytest.importorskip("build")`.

## Local & Empirical Test Results (`Linux devbox 6.18.65 x86_64`, Python `3.12.16`)

| Suite / Check | Result | Notes |
| --- | --- | --- |
| Full local `pytest` (prior to `29ae8ad` fix) | `3 failed, 220 passed, 1 skipped` (114.82s) | All 3 failures fixed; targeted re-run passed (`46 passed`) + CI `10/10` |
| Targeted fix verification (`29ae8ad`) | `26 passed` (25.39s) | `test_storage`, `test_history_integrity_t5`, `test_artifact_size_t3`, `test_skill_installer_g3`, `test_adapters_and_executor_p4` |
| `ruff format --check` / `ruff check .` | PASS | `154 files already formatted`, `All checks passed!` |
| `mypy --strict src` | PASS | `0 issues found in 120 source files` |
| `scripts/check_repo_docs.py` | PASS | `4/4` (`119` Markdown files checked before `CI-RESULTS.md` update) |
| `scripts/check_identity.py` | PASS | `0` forbidden hits (`1` warning in `SOURCES-AND-INTEGRATION.md`) |
| `skills/caliper/tests/validate_package.py` | PASS | `29/29` static checks |
| `md2site build docs --config md2site.config.json --strict` | PASS | `83 pages, 0 errors, 0 warnings` (1414 ms) |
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
| `autocannon`, `k6`, `locust` (G4) | NOT RUN (fixture-tested) | Binaries not installed in VM or default CI runners; not installed globally without approval |
| `scalene 2.4.0`, `memray 1.21.0`, `py-spy 0.4.4`, `pytest-benchmark 5.3.1`, `pyperf 2.11.0` (L1) | **PASS (live run)** | Verified in temp venv `/tmp/venv-l1-tools` + `.venv`; caught/fixed `scalene run -o` CLI & `memray` `top_allocations_by_size` key |
| `jmh 1.37`, `benchmarkdotnet 0.15.8`, `dotnet-trace 11.0.756701` (L2) | **PASS (live run)** | Verified on OpenJDK 21 & .NET 10; caught/fixed `dotnet-trace` `.nettrace` output filename & evented Speedscope self-time |
| `google-benchmark 1.8.3`, `valgrind-3.22.0` (L3) | **PASS (live run)** | Verified via `libbenchmark-dev` & `valgrind --tool=callgrind`; caught/fixed Callgrind `fn=(id)` symbol resolution |
| `criterion 0.5.1` (L4) | **PASS (live run)** | Verified via `cargo bench --bench my_bench` (10 real samples parsed) |
| `samply 0.13.1` (L4) | BLOCKED (`perf_event_paranoid=2`) | Installed & invoked; kernel restricts non-root sampling (`perf_event_paranoid=2`; host sysctl not modified) |
| `cargo-flamegraph` (L4), `perf` (L3) | NOT RUN (fixture-tested) | Not installed (`cargo install` used `cargo-flamegraph` instead of crate `flamegraph`); `perf` unavailable & blocked by `perf_event_paranoid=2` |
| Windows `ctypes` process metrics (T2) | NOT IMPLEMENTED | Linux VM cannot test Win32 APIs; returns `unsupported_process_metrics` honestly |
| G5 lazy-import optimization in `caliper.cli` | DEFERRED | Structural CLI refactor avoided |
| Config schema `1.8` (`analysis.power`, `calibration.*`, `status.stale_baseline_days`) | DEFERRED | Kept schema at `1.7` to avoid churn across 12 schema-version tests |

## Previous Baseline (`v2/p9b`, `3c93c6e`)

- **Lint Run:** https://github.com/Jayfraggs/caliper/actions/runs/50610564380 (`success`)
- **Tests Run:** https://github.com/Jayfraggs/caliper/actions/runs/50610564372 (`success`, 10/10 jobs)
