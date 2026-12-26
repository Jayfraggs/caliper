# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- **GitHub Marketplace prep (`action.yml`):** Added `author` and `branding` (`activity` / `blue`), changed default `install-spec` to `""` (installs the exact checked-out action commit instead of unpublished PyPI `caliper-perf`), pinned upstream actions to `node24` commit SHAs (`setup-python@v7.1.0`, `upload-artifact@v7.0.2`, `github-script@v9.0.0`), routed all inputs through `env:` to prevent expression injection, fail-fast validated unsupported `mode=ab` / invalid modes, warned on unused `base-ref`, handled CLI JSON error payloads cleanly with `ERROR` verdict, normalized `results-path` relative to workspace root, and paginated/guarded PR comments.
- **Docs & release prep:** Updated `README.md` with Marketplace pitch, copy-paste Action usage, inputs/outputs tables, minimal/advanced examples, and versioning/pinning notes; updated `docs/examples/caliper-regression.yml` to `@v2`; added `RELEASE_NOTES.md` and `LAUNCH.md`; noted Action permission scope in `SECURITY.md`.

### Added

- **FX1 / FX2:** Closed regression/analysis/baseline-label/monorepo/safety-matrix gaps; added retrospective audits, 6 split docs, CLI parity flags, and formal `EcosystemDetector` contract.
- **G1 (MCP):** Optional `mcp>=2.0.0` stdio server (`caliper mcp serve`), config `1.6`.
- **G2 (GitHub Actions):** `caliper report --format github-md`, composite `action.yml`, inactive example workflow, and live CI smoke workflow (`action-smoke.yml`).
- **G3 (Skill installer):** Bundled `skills/caliper` in wheel (`caliper/_skill`) and added `caliper skill list|install|status|uninstall`.
- **G4 (HTTP load testing):** `load` category, D-35 loopback/allowlist/caps/redirect safety (config `1.7`), `autocannon`/`k6`/`locust` adapters (D-40 `aggregate_percentiles=true`), managed server lifecycle, and injected-latency regression test.
- **G5 (Dogfooding):** `benchmarks/caliper-self/` suite, evidence-based `budgets.yaml`, `self-bench.yml` workflow, `docs/dogfooding.md`, and `caliper benchmark validate --file`.
- **L1–L4 (Ecosystems):** `scalene`, `memray`, `node-heap-prof` (live-verified on Node 22), JS/TS package-manager & TS runner helpers, `jmh`, `benchmarkdotnet`, `jfr` (live-verified on OpenJDK 21), `dotnet-trace` + shared Speedscope parser, `go-test-bench` & `go-pprof` (live-verified on Go 1.24.3), `google-benchmark`, `valgrind`, Rust build-profile inspection, and `samply` Firefox Profiler JSON parser.
- **T1 (Calibration & MDE):** `caliper calibrate --machine`, seeded MDE simulation via real engine, `caliper budget suggest`, and budget-vs-MDE warnings.
- **T2 (Process metrics):** Opt-in POSIX `os.wait4` metrics in `CommandRunner` and `BenchmarkDefinition.process_metrics`; recorded grandchild accounting & 200-run overhead measurements.
- **T3 (Artifact size budgets):** `size` adapter registered in `AdapterRegistry` with `build_command`, safe globs, reproducible gzip, double-measure determinism check, and unit-parsed absolute thresholds on `PerformanceBudget`.
- **T4 (Interleaved A/B):** `caliper benchmark ab` (detached Git worktrees + `WORKTREE` snapshot + `setup_command` + `ABRecord`), paired bootstrap stats, and 50-trial linear-drift simulation (`4%` paired vs `100%` sequential false alarms).
- **T5 (Tamper-evident history):** SHA-256 hash chain (`caliper/history/chain.py`), legacy `chain_started` commitment, `caliper history seal`, `caliper history events --verify`, `caliper validate --checkpoint`, multiprocessing append test, and 50k-event timing (`1.53s`).
- **I1–I4 (Analysis & UX):** Diagnostic `profile_diff`, `leak_check` estimator + Linux `/proc/<pid>/statm` sampler, read-only `caliper explain` / `caliper status`, and `caliper review` Git diff evidence reviewer.
- **Proof Pack X0 (foundations):** Isolated proof suite (`-m proof`, excluded from `pytest -q`, wheel, and sdist), pinned matrix (`proof/matrix.yaml`, 35 cells: 30 gating + 5 canary), 75-row `proof/requirements.yaml`, JSON Schemas (`proof/schema/`), stdlib validator, dev-only pytest plugin (`proof/plugin.py`) with redaction (`proof/redact.py`) and D-53 helpers, provisioning canary (`tests/proof/canary/`), aggregator (`proof/aggregate.py`), hygiene linter (`proof/lint.py`), local runner (`proof/run.py`), SHA-pinned `.github/workflows/proof-matrix.yml` (NOT RUN on GitHub yet), verified GitHub facts, and cost estimate.
- **Proof Pack X1a (fixtures A):** `caliper.proof.fixture/1` contract (`proof/schema/fixture.schema.json`, `proof/fixtures.py`, validated by `proof.lint`), 5 runnable fixtures (`python`, `javascript`, `typescript`, `go`, `rust`) with all 7 modes (`spin`, `fail`, `crash`, `hang`, `alloc`, `hot`, `counter`), 5 detection-only fixtures with S1 canaries and nested traps, 4 native-framework fixture dirs (`pytest-benchmark`, `pyperf`, `node-protocol`, `benchmarkjs`, `go-test-bench`, `criterion`), `proof/calibrate.py` with measured 30-run Linux startup data (`proof/data/x1a-calibration-linux.json` + `proof/oracles.yaml`), and 30 oracle self-tests (`tests/proof/platform/test_x1a_fixture_oracles.py`).
- **Proof Pack X1b (fixtures B & CI fixes):** Java (`javac`/`java`, `CompileCommand=dontinline`), C# (`dotnet`, `NoInlining`), C/C++ (CMake Release + `cpp-debug` variant, `noinline`), 3 detection-only fixtures, 3 native-framework fixtures (`jmh`, `benchmarkdotnet`, `google-benchmark`), 8-ecosystem `monorepo` fixture with static traps + `proof/edge_fixtures.py` dynamic traps, `unsupported` & `empty` edge fixtures with hand-written golden JSONs (`proof/golden/`), complete 8-language Linux `proof/oracles.yaml` (`proof/data/x1b-calibration-linux.json`), and 19 X1b oracle self-tests. Fixed `CommandRunner` to use `time.perf_counter()` (prevents `0.0 ms` durations on Windows) and fixed bash 3.2 heredoc quoting in `proof-matrix.yml` (macOS cells).
- **Proof Pack X2 (scenario matrix):** Added black-box argv-only CLI runner (`proof/cli_runner.py`), coverage-map generator (`proof/coverage_map.py`, `proof/coverage-map-x2-linux.json`), session-scoped 8-language scenario suite covering steps 1–17 (`tests/proof/scenario/test_language_scenarios.py`), and `docs/proof/findings-during-build.md` (Finding X2-1: `benchmark validate` exits `5` vs `2`, intentionally kept failing for X10). Inlined monotonic spin loops inside `proof_hot`/`proof_cold` across all 8 runnable fixtures for accurate self-time profiling attribution. `main` (`a12fe91`) passed 38/38 `Proof Matrix` and 10/10 `Tests`; X2 CI (`51310929385`) ran all 24 cells (`23/24` hit only X2-1; Windows C++ hit MSVC `NOMINMAX`, fixed on `proof/x3`).
- **Proof Pack X3 (conformance suites):** Added suites S-A through S-J (`tests/proof/conformance/test_{sa..sj}_*.py`, 33 test functions / 59 cases, `proof.lint` coverage **`68/75`**) and archived configs `fixtures/proof/configs/v1_{0..6}.yaml`. Fixed MSVC `#define NOMINMAX` in `fixtures/proof/cpp/main.cpp` (verified in CI `51313144250`: `24/24` X2 cells consistent!). Recorded `X3-1`..`X3-7` (incl. `X3-5` HIGH POSIX `FileLock` race and `X3-7` HIGH Windows `cp1252` `history trends` crash).
- **Proof Pack X4 (platform, install, portability & flake CI):** Added `flake_runs`/`flake_language` CI job to `proof-matrix.yml` (`main` `0917510`, 20× flake **`240/240` PASS, 0 flakes** in `51374500324`). Added X4 groups G-1..G-10 (`tests/proof/platform/test_x4_*.py`), `proof/portability_store.py`, `proof/docker/Dockerfile.alpine`, and `.github/workflows/proof-portability.yml` (3×3 + Alpine **`7/7` PASS** in `51378812226`). Fixed plain-Click `--help` parsing in S-A/S-I. Recorded `X4-1` (`init` `PermissionError` traceback on RO dir) and `X4-2` (non-ASCII benchmark name `ValidationError` traceback).
- **Proof Pack X5 (chaos and robustness):** Added `proof/chaos_invariants.py` (5-invariant checker, self-tested), `chaos` marker in `pyproject.toml`, and C-1..C-7 suites under `tests/proof/chaos/` (`proof.lint`: `96` tests, **`68/75`** reqs). Local Linux passed `20/26`; CI `51385857166` passed `21/25` on Linux/macOS and `18/24` on Windows (caught `X5-5` concurrent `baseline create` `PermissionError` on `current.json`).
- **Proof Pack X6 (statistical validation):** Pre-registered `proof/stat-criteria.yaml` alone at `951b262` (`"pre-register statistical criteria"`). Added `proof/stats_eval.py` (Wilson 95% score interval, deterministic scheduler, dose-response checker, criteria evaluator), `tests/proof/stats/test_wilson.py`, and `tests/proof/stats/test_criteria.py` (`proof.lint`: `99` tests, **`69/75`** reqs). Local Linux pilot passed `3/3` (`40.66s`); CI `51402106779` passed macOS & Windows (Ubuntu caught shared-runner noise `X6-1`).
- **Proof Pack X7 (corpus and drift):** Added `proof/corpus.yaml` (8 real permissively licensed repos with verified 40-char SHAs, never vendored per D-65), cross-platform 19-tool process-spawn audit (`tests/proof/corpus/test_spawn_audit.py`), live shallow-fetch inspection (`test_corpus_detection.py`), seven-state capability contract test (`test_contracts.py`, covering `Q3`), and weekly informational `.github/workflows/proof-canary.yml`. Both CI runs **PASS** (`51406736295`, `51406741137`).
- **Proof Pack X8 (suite sabotage):** Added clean-copy D-64 sabotage runner (`proof/sabotage.py`), 10 exact-anchor defect library (`proof/sabotage/defects.yaml`), harness + live `SAB-001` verification (`tests/proof/sabotage/test_sabotage_harness.py`), coverage closure (`test_coverage_closure.py`), and `.github/workflows/proof-sabotage.yml`. **`proof.lint` reached `75/75` requirements covered (`0` uncovered)**; CI `51407431568` caught `5/10` on Linux.
- **Proof Pack X9 (BEFORE run):** Froze `proof/suite-frozen` at `609559b` (no tags per D-38) and executed full 30-cell `BEFORE` matrix (`51432478884`, `1,297` records: `canary` `90/90`, `corpus` `4/4`). Committed unmodified dataset (`docs/proof/data/before/609559b-609559b/`, manifest SHA-256 verified), full triage (`docs/proof/triage-before.md`, `0` unclassified rows), and summary (`docs/proof/before-summary.md`).
- **Proof Pack X10 (fix loop):** Fixed 12 verified product bugs in `src/caliper/` only (`X2-1`, `X3-1`, `X3-4`, `X3-5` HIGH POSIX `FileLock`, `X3-6`, `X3-7` HIGH `cp1252` JSON/sparkline fallback, `X4-1`, `X4-2`/`X5-4`, `X5-1`, `X5-2` HIGH invalid UTF-8 handling, `X5-3` HIGH missing raw samples check, `X5-5` baseline `current.json` `FileLock`), leaving `proof/` and `tests/proof/` frozen at `proof/suite-frozen` (`609559b`). All static gates and product unit suite (`238 passed, 1 skipped`) pass; documented in `docs/proof/bugs-found.md` and `docs/proof/fix-log.md`.
- **Proof Pack X11 (AFTER run 1 & comparison):** Downloaded and committed unmodified `after-1` dataset (`51446298375`, `1,306` records, manifest SHA-256 verified) under `docs/proof/data/after/7101b01-609559b/run-1/` against frozen suite `609559b`. Mechanical `comparison.json` records **`60` `red->green` flips** (`scenario` 24/24, `chaos` 13, `conformance` 11, `platform` 10, `stats` 1) and **`0` product regressions** (`1` `ENV_INFRA` JS oracle runner-noise flip). Fixed Windows byte-0 `msvcrt.locking` and live-PID orphan cleanup race on `proof/x11` (`3b08058`).
- **Proof Pack X12 (site & publish gate):** Added stdlib-only 13-rule `proof/gate.py`, deterministic 12-page zero-JS zero-external-load `proof/site/build.py`, manual `proof-preview.yml` (never deploys) and gated reviewer-protected `proof-publish.yml`, unit tests (`6/6` passed), and `docs/proof/{README,publishing}.md`. Nothing deployed; gate honestly reports 5/13 passing and 8/13 remaining on current datasets.

## [2.0.0a1] - 2026-12-15

First V2 Alpha release of the Caliper Python toolkit (`caliper-perf`).

### Added

- Benchmark run lifecycle (`BenchmarkExecutor`): correctness gate before measurement (D-11), `CommandRunner` execution, run lock (`.caliper/cache/run.lock`, exit `9`), interrupted-run crash recovery, partial-sample preservation, and exit-code mapping (`3`, `5`, `6`, `7`, `8`, `9`).
- Benchmark adapters: `generic`, `node-protocol`, `pytest-benchmark` (verified on `5.3.1`), `pyperf` (verified on `2.11.0`), `criterion` (fixture-tested), `benchmarkjs` (fixture-tested), and deferred D-09 placeholders (`go-test-bench`, `jmh`, `google-benchmark`).
- `caliper benchmark` (`run`, `new`, `validate`, `runs`, `show`, `compare`, `adapters`) and `caliper baseline` (`create`, `list`, `show`) CLI sub-apps.

### Known limitations

- `criterion` and `benchmarkjs` adapters are fixture-tested only (real `cargo bench` / `npm install benchmark` not run).
- Windows, macOS, Python 3.11/3.13, and GitHub Actions CI have not executed yet.
- Profiling (P5), regression verdicts (P6), guided optimisation (P7), and history/reporting (P8) are not yet implemented.

## [2.0.0rc1] - 2026-12-16

First V2 Release Candidate (`caliper-perf`), integrating the V2 `SKILL.md` router, CLI workflows, compatibility matrix, and verified agent adapter documentation.

### Added

- V2 skill router (`skills/caliper/SKILL.md`), `core/identity.md`, `core/capabilities.md`, `safety/permissions.md`, `compatibility.md`, and 6 CLI `workflows/*.md` modules driving the `caliper` CLI in Toolkit mode with explicit Manual-mode fallback.
- `caliper doctor --json` now emits `toolkit_version`, `config_schema`, and `record_schemas` for skill compatibility detection.
- Six agent adapters (`antigravity`, `claude-code`, `opencode`, `codex`, `gemini-cli`, `portable-agents`) updated from current official documentation (`2026-12-16`) with per-agent verification checklists (`docs/verification/CHECKLIST-*.md`), evidence-only `docs/verification/LOG.md`, and stdlib installer `scripts/install_skill.py`.
- Reconciled V1 `benchmarks/regression-detection.md` and `benchmarks/performance-budgets.md` with `.caliper/budgets.yaml` and P6 verdicts; added CLI scenarios K–O (`NOT RUN`) and `tests/test_skill_package_p9.py`.

## [2.0.0b1] - 2026-12-16

First V2 Beta candidate of the Caliper Python toolkit (`caliper-perf`), completing history, reporting, retention, and optional SQLite indexing.

### Added

- History & reporting (`caliper history`, `caliper report`, `docs/storage.md`): canonical JSON/JSONL queries (`runs`, `baselines`, `experiments`, `profiles`, `events`, `env-diff`, `trends` with intervals & sparklines), deterministic Markdown/JSON reports with verifiable evidence links and atomic `.caliper/reports/index.json`, explicit policy-gated `caliper history prune` (dry-run by default; protected categories untouchable), optional rebuildable SQLite index (`caliper history reindex`), config `1.5` (`1.4 -> 1.5` migration), and complete `caliper validate` checks.
- Guided optimisation engine (`caliper optimise`, `docs/optimisation.md`): enforceable 15-state experiment lifecycle with atomic persistence and crash-resume, hard gates 1–5, `change_type` + diff-based risk escalation (`GREEN`/`AMBER`/`RED`), `SafetyPolicy` approval checkpoints, optional read-only Git capture + non-Git hash/recovery-plan fallback, history-aware prior failure surfacing, config `1.4` (`1.3 -> 1.4` migration), and end-to-end acceptance workflow.
- Regression & analysis engine (`caliper compare`, `caliper regression`, `docs/regression-detection.md`): `.caliper/budgets.yaml` loader (`templates/performance-budget.yaml`), seeded two-sample bootstrap confidence intervals, 5-verdict decision table (`BLOCKED`, `INCONCLUSIVE`, `FAIL`, `WARNING`, `PASS`), `warning`/`fail`/`strict` policy exit-code mapping, 8-factor deterministic bottleneck ranking (`caliper.analysis`), config `1.3` (`1.2 -> 1.3` migration), and synthetic/real-timing regression-injection harness.
- Profiling engine (`caliper profile`, `docs/profiling.md`): `cProfile`, `tracemalloc`, `node-cpuprof` (verified against real tools), `py-spy`, `perf`, `cargo-flamegraph`, `samply`, `generic` (fixture-tested/documented), byte-for-byte original output preservation, overhead disclosure, config `1.2` (`1.1 -> 1.2` migration), and strict isolation from benchmark comparison.

### Changed

- Renamed skill and repository identity to **Caliper** (`skills/caliper/SKILL.md`, `README.md`, `CONTRIBUTING.md`, and `skills/caliper/adapters/*`).
- Restructured the repository so the V1 skill lives in `skills/caliper/` (with its own `LICENSE` copy) and V1 release docs are archived under `docs/history/v1/`.
- Updated adapter install instructions to the copy-the-folder flow (`skills/caliper` -> `<skills-location>/caliper`) and marked all adapters `Status: Documented`.

### Added

- `.gitignore` and `.gitattributes` (LF line endings for text/source/Markdown).
- V1.0.0 audit report (`docs/audits/v1-audit.md`) and V2 architecture/planning docs under `docs/`.
- Repository validation scripts `scripts/check_identity.py` and `scripts/check_repo_docs.py`.
- Python toolkit foundation (`caliper-perf` / `caliper` CLI): strict Pydantic config (`1.0`) + migration framework, atomic locked `JsonStorage`, `CommandRunner` execution service, `SafetyPolicy`, `environment` + `CapabilityRegistry`, `init` / `validate` / `doctor` / `--version` CLI, and GitHub Actions CI workflows.
- Project intelligence (`caliper inspect [--deep] [--save]`, `caliper integrations`): static, non-executing detectors for 8 ecosystems + generic fallback, monorepo workspace discovery, symlink/XML hardening, extended hardware/runtime/Git inspection, and detection-level capability probes.
- Benchmark core (P3): schema `1.0` benchmark/baseline models, pure stdlib statistics (withheld percentiles, Student-t & seeded bootstrap median CIs, Tukey/MAD outliers, drift & warmup flags), sampling-plan provenance, config `1.1` (`1.0 -> 1.1` migration), environment comparability, `BenchmarkStore`, immutable baselines with supersession, neutral informational comparison, and `caliper validate` recomputation/hash checks.

## [1.0.0] - 2026-11-30

First release of **Performance Engineer** (project identifier: Caliper).

*Note: Released under the name Performance Engineer; the product is now **Caliper**.*

### Added

- Master router [SKILL.md](skills/caliper/SKILL.md) with Agent Skills frontmatter, engagement rules, the 12-step loop, domain and language routing, guarded autonomy summary, evidence rules, and a module index.
- **Core** modules: operating principles with an evidence ladder; stack detection and tool inventory; profiling workflow; optimization workflow; validation rules with a rejection protocol; GREEN/AMBER/RED risk classification with an approval request format; continuous monitoring; continuous integration guidance; review checklist.
- **Profiling** modules for CPU, memory, GPU and accelerators, I/O and network, concurrency, database, system-level (including mobile, desktop, embedded), runtime and compiler, and scalability.
- **Language** modules for Python, Rust, JavaScript and TypeScript, C and C++, Java, Go, and C#, plus a generic fallback workflow for other languages.
- **Benchmark** modules: benchmark design, statistical validity, regression detection, performance budgets (derived from measured variance, no universal thresholds), load testing (including coordinated omission), and reporting.
- **Pattern** modules: algorithmic complexity, data structures and layout, memory and allocation, caching, parallelism, database optimization, data processing and serialization.
- **Adapters** for Claude Code, OpenCode, OpenAI Codex, and Gemini CLI, plus a portable guide for any Markdown-based agent, with native, configured, and unavailable features distinguished and no invented configuration schemas.
- **Templates**: baseline, benchmark results, optimization proposal, performance report, regression report, and performance ledger.
- **Examples**: Python (with measured results from an actual run), Rust, web, database (approval flow), and AI inference. Examples other than Python are structure demonstrations with placeholders for measurements.
- **Tests**: ten scenario tests with a test matrix, acceptance criteria and agent-run rubric, a skill-validation guide, a validation report, and `validate_package.py`, a standard-library static validator.
- Project documentation: README with the Caliper logo, CONTRIBUTING, SOURCES-AND-INTEGRATION (research on four reference repositories and licence review), and an MIT LICENSE.

### Known limitations

- No real coding-agent integration tests were run for this release; scenario results are NOT RUN. Only static package validation was performed.
- Agent adapter details were verified against official documentation at authoring time and may change; each adapter says how to re-verify.
- Hook configurations and plugin manifests are intentionally not shipped.
- Non-Python examples contain placeholders instead of measurements.
