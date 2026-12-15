# Caliper V2 Roadmap

## Stage Plan and Milestones

| Stage | Spec Phase | Milestone Tag (D-04) | Delivers |
|---|---|---|---|
| **P0** | 0 | — | V1 audit, identity migration to `caliper`, restructure into `skills/caliper/` and `docs/`, architecture & planning docs (no Python toolkit code) |
| **P1** | 1 | — | `pyproject.toml` (`caliper-perf` / `caliper`), Typer CLI skeleton (`--version`, `init`, `validate`, `doctor`), config schema `1.0`, JSON/lock/backup storage, `CommandRunner` execution service, safety policy, import-layering test, CI workflows |
| **P2** | 2 | — | Read-only project intelligence (`detection`, `environment`), `inspect [--deep]` / `inspect --save`, `integrations` capability registry (Python, Rust, JS/TS, generic) |
| **P3** | 3a | — | Benchmark core: statistics (withheld percentiles, seeded bootstrap & t-intervals, outlier reporting), definitions, raw/summary store, immutable baselines, config `1.1` migration (no process execution) |
| **P4** | 3b | `2.0.0a1` (Alpha) | Benchmark run lifecycle, adapters (`pytest-benchmark`, `pyperf`, `Criterion`, `benchmark.js`, generic), `benchmark` and `baseline` CLI commands |
| **P5** | 4 | — | Profiling engine, capability-aware adapters (CPU/memory/allocation), normalised results with original output preservation, `profile` CLI |
| **P6** | 5 | — | Analysis & bottleneck ranking, environment comparability, `.caliper/budgets.yaml`, `compare` & `regression` CLI (`warning`/`fail`/`strict`), regression-injection test suite |
| **P7** | 6 | — | Guided optimisation lifecycle (`optimise`), hypothesis-to-decision tracking, correctness gating, GREEN/AMBER/RED approval enforcement |
| **P8** | 7 | `2.0.0b1` (Beta) | Append-only `history/events.jsonl`, `history` queries & `--dry-run` prune, Markdown/JSON `report`, optional rebuildable SQLite index |
| **P9** | 8 | `2.0.0rc1` | V2 skill integration (`/caliper`), 6 agent adapters (including Google Antigravity, D-17), compatibility matrix, live-agent verification checklists |
| **P10** | 9 | `2.0.0` | Cross-platform hardening, minimum-dependency & multi-Python matrix, release workflows, honest gate table (`2.0.0` only when all gates pass) |

## Explicitly Deferred (D-09)

- **Go (`go test -bench`), JMH (Java), and Google Benchmark (C++) adapters** are registered as "documented, not implemented" in the capability registry and covered by the extension guide. They may be considered as an optional stretch in P10 if time remains.

## Non-Goals for V2 (`SPEC-DIGEST.md` §13)

- Hosted dashboard, cloud storage, central database, or distributed benchmarking.
- Automatic production monitoring or autonomous architectural rewrites.
- Predictive regression models.
- Automatic PR creation, automatic `git commit`/`push`, or multi-agent coordination.
- Mandatory telemetry, user accounts, or requiring every optional profiler to be installed.
- Requiring an LLM to execute measurements or compute statistics.
