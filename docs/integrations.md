# Tool & Agent Integrations

## 1. Benchmark & Profiler Tool Integrations

Run `caliper integrations --json` to inspect live host capabilities (`available`, `unavailable`, `unsupported_platform`, `missing_dependency`, `incompatible_version`, `execution_failed`, `results_unsupported`).

- **Benchmark adapters:** `generic`, `node-protocol`, `pytest-benchmark`, `pyperf`, `criterion`, `benchmarkjs` (see [benchmark-adapters.md](benchmark-adapters.md)).
- **Profilers:** `cProfile`, `tracemalloc`, `node-cpuprof`, `py-spy`, `perf`, `cargo-flamegraph`, `samply`, `generic` (see [profiling.md](profiling.md)).

## 2. Coding Agent Integrations

See [agent-integration.md](agent-integration.md) for the full adapter matrix (Google Antigravity, Claude Code, OpenCode, OpenAI Codex, Gemini CLI, Portable Markdown Agents — all currently `Documented`).
