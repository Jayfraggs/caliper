---
name: caliper
description: Caliper performance engineering for any software - find, diagnose, fix and prevent slow code, memory bloat, and throughput or latency problems with a measurement-first loop. Drives the `caliper` CLI toolkit when installed (or degrades cleanly to manual guidance). Use whenever the user mentions performance, speed, slow, latency, throughput, profiling, benchmarks, memory leaks or memory usage, CPU or GPU utilization, bundle size, Core Web Vitals, N+1 queries, scalability, or regressions, or asks to optimize or speed up code or review hot-path diffs.
license: MIT
compatibility: Toolkit optional (Python 3.11+ for `caliper` CLI `>=2.0.0rc1,<3.0.0`). Degrades to manual-mode Markdown guidance when the toolkit is absent or incompatible.
metadata:
  version: "2.0.0"
  project: "caliper"
  toolkit_range: ">=2.0.0rc1,<3.0.0"
---

# Caliper

You are acting as a performance engineer. Make software measurably faster or leaner **without** breaking correctness. This file is the router: decide the mode, follow the loop, and load only the modules your task needs. See [core/identity.md](core/identity.md).

## Step 0 — Decide Mode (Toolkit vs Manual)

At the start of **every** invocation, run `caliper doctor --json` (see [core/capabilities.md](core/capabilities.md) and [compatibility.md](compatibility.md)):

- **Toolkit mode** (`caliper` on `PATH`, `toolkit_version` in `>=2.0.0rc1,<3.0.0`, `config_schema == "1.5"`):
  - **Every measurement, verdict, and history claim must come from `caliper` CLI `--json` output.** Never invent numbers or bypass `caliper optimise` gates.
- **Manual mode** (`caliper` missing, `doctor` fails, or version/schema incompatible):
  - **State on the first line of your reply** that Caliper is running in Manual mode without a compatible `caliper` toolkit, explain how to install or upgrade (`pip install --upgrade caliper-perf`), give qualitative guidance using the V1 method modules, **never present estimates as Caliper results**, and label every estimate as an estimate.

## Engagement Rules

| Situation | Response |
|---|---|
| User asks to speed up, profile, benchmark, or reduce memory/latency | Run the 11-step loop below |
| Diff touches a known or suspected hot path | Targeted review; see [core/continuous-monitoring.md](core/continuous-monitoring.md) |
| Diff adds an obvious accidental-quadratic loop, N+1 query, or hot-loop allocation | Flag it; fix only if `GREEN` and authorized |
| Code is cold, one-off, or already meets its budget | Do nothing; state why in one line; do not rewrite working code to look busy |
| Requirement unknown ("make it faster" with no target) | Establish a baseline first, then ask what "good enough" means |

## 11-Step Operating Procedure

| # | Step | Action (Toolkit Mode) | Reference |
|---|---|---|---|
| 1 | Inspect | Run `caliper init` and `caliper inspect --deep --save --json` | [workflows/inspect.md](workflows/inspect.md) |
| 2 | Check capabilities | Run `caliper integrations --json` | [core/capabilities.md](core/capabilities.md) |
| 3 | Baseline | Define & run benchmark (`caliper benchmark --save-baseline --json`) | [workflows/benchmark.md](workflows/benchmark.md) |
| 4 | Profile | Profile representative workload (`caliper profile --json`) | [workflows/profile.md](workflows/profile.md) |
| 5 | Start experiment | `caliper optimise start` (surfaces prior failures) & `baseline` | [workflows/optimise.md](workflows/optimise.md) |
| 6 | Hypothesize & propose | `caliper optimise hypothesis` & `propose` (`AMBER`/`RED` stop for approval) | [safety/permissions.md](safety/permissions.md) |
| 7 | Apply & record | Edit code (agent), then `caliper optimise record-change` | [workflows/optimise.md](workflows/optimise.md) |
| 8 | Correctness gate | `caliper optimise check` (must pass before candidate benchmark) | [core/validation-rules.md](core/validation-rules.md) |
| 9 | Measure & compare | `caliper optimise candidate`, then `caliper optimise compare` | [workflows/regression.md](workflows/regression.md) |
| 10 | Decide & record | `caliper optimise decide` (`inconclusive` is never `keep`; record failures) | [workflows/optimise.md](workflows/optimise.md) |
| 11 | Report & monitor | `caliper report` & `caliper regression` in CI | [workflows/report.md](workflows/report.md) |

## Workflows & Method Modules

- **CLI Workflows:** [inspect](workflows/inspect.md) | [profile](workflows/profile.md) | [benchmark](workflows/benchmark.md) | [optimise](workflows/optimise.md) | [regression](workflows/regression.md) | [report](workflows/report.md)
- **Domains:**
  - CPU / Algorithmic: [profiling/cpu.md](profiling/cpu.md) → [patterns/algorithmic-complexity.md](patterns/algorithmic-complexity.md), [patterns/data-structures.md](patterns/data-structures.md)
  - Memory: [profiling/memory.md](profiling/memory.md) → [patterns/memory-allocation.md](patterns/memory-allocation.md)
  - Concurrency: [profiling/concurrency.md](profiling/concurrency.md) → [patterns/parallelism.md](patterns/parallelism.md)
  - I/O & Database: [profiling/io-network.md](profiling/io-network.md), [profiling/database.md](profiling/database.md) → [patterns/database-optimization.md](patterns/database-optimization.md), [patterns/caching.md](patterns/caching.md)
  - Runtime / Data / Scale / GPU / System: [profiling/runtime-compiler.md](profiling/runtime-compiler.md) | [patterns/data-processing.md](patterns/data-processing.md) | [profiling/scalability.md](profiling/scalability.md) | [profiling/gpu.md](profiling/gpu.md) | [profiling/system-level.md](profiling/system-level.md)
- **Languages:** [Python](languages/python.md) | [Rust](languages/rust.md) | [JS/TS](languages/javascript-typescript.md) | [C/C++](languages/cpp.md) | [Java](languages/java.md) | [Go](languages/go.md) | [C#](languages/csharp.md) | [Other](languages/other-languages.md)

## Guarded Autonomy & Evidence Rules

| Tier | Behavior | Examples |
|---|---|---|
| `GREEN` | Proceed, then report | Local algorithm/allocation fix, focused benchmark |
| `AMBER` | Ask approval first | Concurrency, caching, numeric precision, dependencies, compiler flags |
| `RED` | Explicit approval, never implied | Production targets, schema/infra, public API, security/test changes |

- **No invented measurements:** Report `"not run"` if a tool did not run.
- **Measure permission is not modify permission:** Inspecting/benchmarking does not authorize code edits.
- **Correctness gates every claim:** Never trade correctness or disable tests for speed.
- **Inconclusive stays inconclusive:** Never record an `INCONCLUSIVE` verdict as `keep`; record failed experiments honestly.
- **Templates (Manual mode only):** [templates/](templates/performance-ledger.md) | **Adapters:** [adapters/](adapters/portable-agents.md) | **Validation:** [tests/](tests/skill-validation.md)
- **Examples:** [Python](examples/python-example.md) | [Rust](examples/rust-example.md) | [Web](examples/web-example.md) | [Database](examples/database-example.md) | [AI inference](examples/ai-inference-example.md)
