# Caliper V2 Implementation Backlog

Checklist derived from the V2 specification phases and prompt pack stages (P0–P10).

## Phase 0 / Stage P0 — Audit, Rename, Restructure
- [x] Add `.gitignore` and `.gitattributes` (LF line endings)
- [x] Produce V1.0.0 audit report (`docs/audits/v1-audit.md`)
- [x] Restructure repo into `skills/caliper/`, `docs/history/v1/`, `docs/`, `scripts/`
- [x] Migrate identity to `caliper` and add `scripts/check_identity.py`
- [x] Scope `validate_package.py` to `skills/caliper/`, add `scripts/check_repo_docs.py`, archive V1 report
- [x] Write V2 architecture, schemas, migration plan, roadmap, backlog, and decisions docs

## Phase 1 / Stage P1 — Toolkit Foundation
- [ ] Create `pyproject.toml` (`caliper-perf` distribution, `caliper` package/CLI, Python 3.11+, minimal runtime deps: Typer, Pydantic v2, PyYAML)
- [ ] Implement `L0` (`models`, `utils`) including schema envelopes and UTC/ID helpers
- [ ] Implement `L1` (`config` schema `1.0`, `safety` GREEN/AMBER/RED policy, `storage` atomic JSON/JSONL, file locking, `.caliper/backups/`)
- [ ] Implement `L2` (`execution.CommandRunner` with arg arrays, timeouts, cleanup, env control, no shell strings)
- [ ] Implement `L7` (`cli`: `--version`, `init`, `validate`, `doctor`, central exit-code registry 0–9)
- [ ] Add automated import-layering test, doc/CLI sync test, and GitHub Actions CI workflows (Linux/macOS/Windows)

## Phase 2 / Stage P2 — Project Intelligence
- [ ] Implement `L3` (`environment` metadata, `detection` for Python, Rust, JS/TS, generic fallback; no symlinked file traversal)
- [ ] Implement `integrations` capability registry (`available`, `unavailable`, `unsupported_platform`, `missing_dependency`, etc.)
- [ ] Implement `caliper inspect [--deep]` (read-only) and `caliper inspect --save` (`.caliper/project.json`)
- [ ] Add unit and integration tests for project detection (without executing project code)

## Phase 3 / Stage P3 — Benchmark Core
- [ ] Implement statistics module (mean, median, stddev, min, max, count; withheld percentiles below `1/(1-p)`; seeded bootstrap median CI + t-interval for `n >= 10`; outlier reporting without removal)
- [ ] Implement benchmark definitions, raw sample preservation, and summary recomputation (`caliper validate`)
- [ ] Implement immutable baselines (`supersedes` link, explicit `--replace`)
- [ ] Implement config schema `1.1` (`benchmarking.*`, `storage.retain_raw_data`, `safety.max_parallel_benchmarks`) with backup + migration
- [ ] Run CI coverage simulation study (verify nominal ~95% coverage)

## Phase 4 / Stage P4 — Benchmark Runner, Adapters, CLI (`2.0.0a1`)
- [ ] Implement benchmark run lifecycle (prepare, warmup, measure, raw capture, status mapping `completed`/`failed`/`timed_out`/`interrupted`/`insufficient_samples`/`correctness_failed`)
- [ ] Implement adapters: `pytest-benchmark`, `pyperf`, `Criterion`, `benchmark.js`, generic custom command
- [ ] Implement `caliper benchmark` and `caliper baseline` CLI commands (informational comparison only, no verdicts)
- [ ] Verify real-tool behavior where installed; fixture-test where absent

## Phase 5 / Stage P5 — Profiling Engine
- [ ] Implement `profiling` engine and capability-aware adapters (CPU, memory, allocation, etc.)
- [ ] Preserve original profiler output; return normalised result; disclose profiling overhead
- [ ] Add config schema `1.2` (`profiling.*`) and `caliper profile` CLI command

## Phase 6 / Stage P6 — Analysis and Regression Detection
- [ ] Implement bottleneck ranking (impact, frequency, resource use, confidence, complexity, risk)
- [ ] Implement `.caliper/budgets.yaml` (`templates/performance-budget.yaml`) and regression engine (`PASS`, `WARNING`, `FAIL`, `INCONCLUSIVE`, `BLOCKED`)
- [ ] Implement `caliper compare` and `caliper regression` (`warning`, `fail`, `strict` policies; max `WARNING` without budget)
- [ ] Add config schema `1.3` (`analysis.*`, `regression.*`) and regression-injection test suite (true & false positives)
- [ ] Reconcile `skills/caliper/benchmarks/regression-detection.md` and `performance-budgets.md` with P6 behavior

## Phase 7 / Stage P7 — Guided Optimisation
- [ ] Implement `experiments` engine (one hypothesis per experiment, correctness gate, `keep`/`revert`/`revise`/`inconclusive`/`rejected`/`blocked`)
- [ ] Enforce GREEN/AMBER/RED approval checks and `auto_revert_failed_changes: false` (D-23)
- [ ] Add config schema `1.4` (`optimisation.*`) and `caliper optimise` CLI command

## Phase 8 / Stage P8 — History and Reporting (`2.0.0b1`)
- [ ] Implement append-only `.caliper/history/events.jsonl` and `caliper history` queries
- [ ] Implement `caliper history prune --dry-run` (never auto-deletes baselines or experiments, D-21)
- [ ] Implement Markdown and JSON `caliper report`
- [ ] Implement optional rebuildable SQLite index (`.caliper/database/caliper.sqlite`) and config schema `1.5`

## Phase 9 / Stage P9 — Skill and Agent Adapters (`2.0.0rc1`)
- [ ] Update `skills/caliper/SKILL.md` and modules to route measurements through `caliper` CLI while remaining standalone-installable
- [ ] Re-verify all 5 existing adapters (`claude-code`, `opencode`, `codex`, `gemini-cli`, `portable-agents`) against current docs and add Google Antigravity adapter (D-17)
- [ ] Complete compatibility matrix and produce live-agent verification checklists

## Phase 10 / Stage P10 — Hardening and Release (`2.0.0`)
- [ ] Run full acceptance workflow end-to-end and cross-platform CI (Linux, macOS, Windows)
- [ ] Verify minimum-dependency matrix and Python 3.11 / 3.12 / 3.13 builds
- [ ] Verify PyPI distribution availability (`caliper-perf`, D-05) and clean-venv wheel install
- [ ] Produce honest release gate table before tagging `2.0.0`
