# Caliper V2 Release Gate Table (`2.0.0rc1`)

Version remains **`2.0.0rc1`** (not `2.0.0`) because several optional-tool, agent-adapter, and publish gates are `NOT VERIFIED` or `DEFERRED`.

| Category | Gate Item | Status | Evidence | Owner if not PASS |
| --- | --- | --- | --- | --- |
| Product | Identity consistent (`caliper` / `caliper-perf` / `/caliper`) | PASS | `scripts/check_identity.py` (0 forbidden hits, 1 warning); `pyproject.toml` | — |
| Product | Final PyPI distribution name availability (`caliper-perf`) | PASS | HTTP `404` on `https://pypi.org/pypi/caliper-perf/json` (`caliper` is `200`, taken) | — |
| Platform | Core suite on Linux (`ubuntu-latest` × 3.11, 3.12, 3.13 + min-deps) | PASS | `docs/release/CI-RESULTS.md` (run `51122795581`) | — |
| Platform | Core suite on macOS (`macos-latest` × 3.11, 3.12, 3.13) | PASS | `docs/release/CI-RESULTS.md` (run `51122795581`) | — |
| Platform | Core suite on Windows (`windows-latest` × 3.11, 3.12, 3.13) | PASS | `docs/release/CI-RESULTS.md` (run `51122795581`) | — |
| Measurement | Workloads definable, repeatable, raw samples preserved, env captured | PASS | `tests/test_benchmark_core_p3.py`, `tests/test_adapters_and_executor_p4.py` | — |
| Measurement | Real external benchmark tools (`pytest-benchmark`, `pyperf`, `criterion`, `benchmark.js`, `autocannon`, `k6`, `locust`, `jmh`, `benchmarkdotnet`, `google-benchmark`) | NOT VERIFIED | Adapters unit/fixture-tested (`go-test-bench` verified on `go1.24.3`); others not live-run | Maintainer / CI with tools installed |
| Profiling | Modular adapters, original output preserved, analysis findings wired | PASS | `tests/test_profiling_p5.py`, `node-heap-prof` (Node 22), `jfr` (OpenJDK 21), `go-pprof` (Go 1.24.3) | — |
| Profiling | Real external profilers (`py-spy`, `perf`, `samply`, `scalene`, `memray`, `dotnet-trace`, `valgrind`, `cargo-flamegraph`) | NOT VERIFIED | Fixture-parsed and permission paths tested; live external binaries not run | Maintainer on target OS |
| Optimisation | Guided lifecycle, baselines preserved, approval gates, history recorded | PASS | `tests/test_optimisation_p7.py`, `tests/test_skill_package_p9.py` | — |
| Regression | Configurable budgets, D-19 no-budget cap (`WARNING`), persisted `.caliper/regressions/` | PASS | `tests/test_regression_and_analysis_p6.py`, `docs/regression-detection.md` | — |
| Storage | Standalone JSON/JSONL, optional rebuildable SQLite index, tamper-evident hash chain | PASS | `tests/test_storage.py`, `tests/test_history_and_reporting_p8.py`, `tests/test_history_integrity_t5.py` | — |
| Security | `SECURITY.md`, `docs/security-model.md`, `THIRD-PARTY-NOTICES.md`, secrets/network scan | PASS | Zero secret hits in `git ls-files`; single-subprocess-owner enforced (`test_only_execution_runner_imports_subprocess`) | — |
| Agent integration | Portable skill package validated + wheel bundling (`caliper skill`) | PASS | `skills/caliper/tests/validate_package.py` (`29/29`), `tests/test_skill_installer_g3.py` | — |
| Agent integration | Optional MCP server (`mcp>=2.0.0`) live in-process client test | PASS | `tests/test_mcp_g1.py` (`15 passed` in isolated temp venv) | — |
| Agent integration | Live host invocation across Claude Code, OpenCode, Codex, Gemini CLI, Antigravity | NOT VERIFIED | Checklists under `docs/verification/`; live host tests require user environments | User |
| Distribution | Wheel & sdist build + clean-venv install without source tree | PASS | `caliper_perf-2.0.0rc1-py3-none-any.whl` (`322,151 B`, `175` files, incl. `caliper/_skill/`) | — |
| Distribution | `twine check` | NOT VERIFIED | `twine` not installed in local `.venv`; included in `.github/workflows/release.yml` | CI (`release.yml`) / Maintainer |
| Distribution | PyPI publishing via Trusted Publishing | NOT VERIFIED | `.github/workflows/release.yml` written & YAML-validated; publish not exercised | User (one-time PyPI setup + tag) |
| Documentation | Repo docs checks + `md2site` strict static docs build | PASS | `scripts/check_repo_docs.py` (4/4); `md2site build docs --config md2site.config.json --strict` (`83 pages`, 0 errors, 0 warnings); CI run `51122795681` | — |
| CI Workflows | Composite `action.yml` (G2) and `self-bench.yml` (G5) | PASS | `action-smoke.yml` (`51122795425`), `self-bench.yml` (`51122795689`) | — |
| Stretch | `nsight` profiler, `divan` / nightly `#[bench]`, Windows `ctypes` process metrics | DEFERRED | Documented honestly; not implemented | Post-2.0 |
