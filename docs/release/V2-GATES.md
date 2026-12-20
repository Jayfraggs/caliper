# Caliper V2 Release Gate Table (`2.0.0rc1`)

Version remains **`2.0.0rc1`** (not `2.0.0`) because several optional-tool, agent-adapter, and publish gates are `NOT VERIFIED` or `DEFERRED`.

| Category | Gate Item | Status | Evidence | Owner if not PASS |
| --- | --- | --- | --- | --- |
| Product | Identity consistent (`caliper` / `caliper-perf` / `/caliper`) | PASS | `scripts/check_identity.py` (0 forbidden hits, 1 warning); `pyproject.toml` | — |
| Product | Final PyPI distribution name availability (`caliper-perf`) | PASS | HTTP `404` on `https://pypi.org/pypi/caliper-perf/json` (`caliper` is `200`, taken) | — |
| Platform | Core suite on Linux (`ubuntu-latest` × 3.11, 3.12, 3.13 + min-deps) | PASS | `docs/release/CI-RESULTS.md` (run `50610564372`) | — |
| Platform | Core suite on macOS (`macos-latest` × 3.11, 3.12, 3.13) | PASS | `docs/release/CI-RESULTS.md` (run `50610564372`) | — |
| Platform | Core suite on Windows (`windows-latest` × 3.11, 3.12, 3.13) | PASS | `docs/release/CI-RESULTS.md` (run `50610564372`) | — |
| Measurement | Workloads definable, repeatable, raw samples preserved, env captured | PASS | `tests/test_benchmark_core_p3.py`, `tests/test_adapters_and_executor_p4.py` | — |
| Measurement | Real external benchmark tools (`pytest-benchmark`, `pyperf`, `criterion`, `benchmark.js`) | NOT VERIFIED | Adapters unit/fixture-tested; real tool execution not re-run in P10 | Maintainer / CI with tools installed |
| Profiling | Modular adapters, original output preserved, analysis findings wired | PASS | `tests/test_profiling_p5.py` (includes `observed`/`inference`/`hypothesis`/`recommendation` linked to `profile_id`) | — |
| Profiling | Real external profilers (`py-spy`, `perf`, `samply`) | NOT VERIFIED | Fixture-parsed and permission paths tested; live external binaries not run | Maintainer on target OS |
| Optimisation | Guided lifecycle, baselines preserved, approval gates, history recorded | PASS | `tests/test_optimisation_p7.py`, `tests/test_skill_package_p9.py` | — |
| Regression | Configurable budgets, D-19 no-budget cap (`WARNING`), persisted `.caliper/regressions/` | PASS | `tests/test_regression_and_analysis_p6.py`, `docs/regression-detection.md` | — |
| Storage | Standalone JSON/JSONL, optional rebuildable SQLite index (incl. `regressions`) | PASS | `tests/test_storage.py`, `tests/test_history_and_reporting_p8.py`, `tests/test_regression_and_analysis_p6.py` | — |
| Security | `SECURITY.md`, `docs/security-model.md`, `THIRD-PARTY-NOTICES.md`, secrets/network scan | PASS | Zero secret hits in `git ls-files`; zero outbound network imports in `src/caliper/` | — |
| Agent integration | Portable skill package validated | PASS | `skills/caliper/tests/validate_package.py` | — |
| Agent integration | Live host invocation across Claude Code, OpenCode, Codex, Gemini CLI, Antigravity | NOT VERIFIED | Checklists under `docs/verification/`; live host tests require user environments | User |
| Distribution | Wheel & sdist build + clean-venv install without source tree | PASS | `caliper_perf-2.0.0rc1-py3-none-any.whl` (`py.typed: True`); `caliper --version` and `doctor --json` passed in `/tmp/caliper-clean-venv` | — |
| Distribution | `twine check` | NOT VERIFIED | `twine` not installed in local `.venv`; included in `.github/workflows/release.yml` | CI (`release.yml`) / Maintainer |
| Distribution | PyPI publishing via Trusted Publishing | NOT VERIFIED | `.github/workflows/release.yml` written & YAML-validated; publish not exercised | User (one-time PyPI setup + tag) |
| Documentation | Repo docs checks + `md2site` strict static docs build | PASS | `scripts/check_repo_docs.py` (4/4); `md2site build docs --config md2site.config.json --strict` (50 pages, 0 errors, 0 warnings) | — |
| Stretch | Go (`go test -bench`), JMH, Google Benchmark adapters (D-09) | DEFERRED | Registered as documented, not implemented | Post-2.0 |
