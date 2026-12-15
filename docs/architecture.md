# Caliper V2 Architecture

Caliper is a cross-platform, local-first performance engineering system. It separates **reasoning and editing** (the portable Agent Skill) from **measurement, validation, and persistence** (the Python toolkit).

## 1. Three-Layer Model

1. **Layer A — Agent Skill (`skills/caliper/`):** Reasons about performance, plans investigations, interprets evidence, proposes hypotheses, and requests approvals (GREEN/AMBER/RED). Never calculates or invents measurements.
2. **Layer B — Python Toolkit (`caliper` CLI + library, planned P1+):** The sole authoritative source of measurements, statistics, regression verdicts, safety enforcement, and local storage.
3. **Layer C — Local Project Data (`.caliper/`, planned P1+):** Local-first JSON/JSONL store for config, project metadata, benchmark definitions, raw samples, baselines, profiles, experiments, history, reports, backups, and an optional rebuildable SQLite index.

## 2. Component Boundaries

| Component | Owns | Must not own |
|---|---|---|
| Agent skill | Reasoning, workflow routing, hypothesis formation, approval requests | Raw measurement calculations or fabricated outputs |
| CLI (`cli`) | User interface, argument parsing, JSON/human output, exit codes | Language-specific profiling internals |
| Project detector (`detection`, `environment`) | Project, runtime, tool, and hardware/OS identification | Optimisation decisions or executing project code |
| Execution service (`execution`) | Central `CommandRunner` (arg arrays, cwd/timeout/env/limits, cleanup, approval checks) | Business logic or persistence |
| Benchmark engine (`benchmarking`) | Benchmark lifecycle, adapter orchestration, sample collection | Modifying project source code |
| Profiling engine (`profiling`) | Profiler availability/compatibility, execution orchestration, normalised result parsing | Arbitrary project rewrites |
| Analysis / regression (`analysis`, `comparison`, `regression`) | Descriptive stats, CIs, bottleneck ranking, budget evaluation, verdicts | Correctness assumptions or unmeasured claims |
| Experiment engine (`experiments`) | Hypothesis-to-decision lifecycle, correctness gating, evidence linking | Unapproved risky changes |
| History & reporting (`history`, `reporting`) | Append-only JSONL events, baselines, retention proposals, Markdown/JSON reports | Modifying source data or auto-deleting baselines |

## 3. End-to-End Workflow

```mermaid
flowchart LR
  I["Inspect (read-only)"] --> P["Profile (bottlenecks)"]
  P --> B["Baseline Benchmark"]
  B --> A["Analyse and Rank"]
  A --> H["Hypothesise"]
  H --> O["Optimise (GREEN/AMBER/RED)"]
  O --> V["Validate Correctness"]
  V --> C["Candidate Benchmark and Compare"]
  C --> R["Record (keep / revise / revert)"]
```

## 4. Toolkit Import Layering Rules

Every module in `caliper` may import **only from strictly lower layers** (no same-layer cross-dependencies unless explicitly refactored into a lower layer, and zero upward imports). P1 turns this table into an automated import-graph test.

| Layer | Packages / Modules | Responsibility |
|---|---|---|
| **L0** | `models`, `utils` | Pure data models, schemas, IDs, UTC timestamps, path/text helpers |
| **L1** | `config`, `storage` | Config loading/migration, JSON/JSONL/lock/backup store |
| **L2** | `safety`, `integrations` | GREEN/AMBER/RED policy checks, integration capability registry |
| **L3** | `execution` | Central `CommandRunner` subprocess service (no ad hoc `subprocess` calls elsewhere) |
| **L4** | `environment` | OS/hardware/runtime metadata, git inspection, and doctor diagnostics |
| **L5** | `detection` | Read-only project detection, monorepo discovery, and `inspect` |
| **L6** | `benchmarking`, `profiling` | Benchmark lifecycle + adapters; profiling lifecycle + adapters |
| **L7** | `analysis`, `comparison`, `regression` | Statistics, bottleneck ranking, environment comparability, budgets, verdicts |
| **L8** | `experiments`, `history`, `reporting` | Guided optimisation lifecycle, event log/queries, Markdown/JSON report rendering |
| **L9** | `cli` | Typer CLI commands, exit code mapping, human/JSON formatting |

### Architectural Invariants

- **Single execution boundary:** All subprocesses run through `L2 execution` (`CommandRunner`). Adapters in `L4` never spawn processes directly and never write to storage directly (D-13).
- **Agent independence:** Core toolkit layers (`L0`–`L7`) never depend on specific coding-agent formats; agent specifics live only in `skills/caliper/adapters/`.
- **Optional tools stay optional:** Missing profilers or third-party benchmark tools return structured capability statuses (`unavailable`, `missing_dependency`, etc.) and never break core commands.
