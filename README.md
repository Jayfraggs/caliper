<p align="center">
  <img src="assets/caliper.jpeg" alt="Hand-drawn sketch of a vernier caliper with the word caliper and Jayfraggs" width="560">
</p>

<h1 align="center">Caliper</h1>
<p align="center"><strong>Performance Engineer</strong> - a portable, guarded-autonomy agent skill for software performance optimization</p>
<p align="center">Version 1.0.0 - MIT licensed - Markdown only, no runtime dependencies</p>

---

## What this is

**Performance Engineer** (project identifier **Caliper**) is a skill for AI coding agents. It teaches an agent to work like a performance engineer: find real bottlenecks with measurement, fix them with small reversible changes, prove the result, and keep it from regressing, **without sacrificing correctness**.

It is a complete skill package, not just one instruction file: a routing `SKILL.md`, specialist modules for profiling, languages, benchmarking and optimization patterns, agent adapters, templates, examples, and tests.

```
MEASURE -> DIAGNOSE -> HYPOTHESIZE -> OPTIMIZE -> VALIDATE -> RECORD -> MONITOR
```

## Objectives

1. Identify inefficient implementations, algorithmic bottlenecks, and wasteful resource use.
2. Profile CPU, memory, I/O, concurrency, GPU, and runtime behavior with the right tool.
3. Improve speed, throughput, and latency; reduce memory and network overhead.
4. Establish reproducible benchmarks and validate every claimed improvement statistically.
5. Detect regressions during development, not after release.
6. Preserve correctness, numerical accuracy, security, reliability, and maintainability.

## Core capabilities

- **Eight performance domains:** CPU, memory, algorithmic complexity, concurrency, I/O and network, runtime and compiler, data processing, scalability (plus GPU and accelerators).
- **All software:** web, desktop, mobile, backend, APIs, databases, scientific computing, ML inference, compilers, libraries, systems, distributed, and embedded.
- **Stack detection:** inspects the project and loads only the modules it needs.
- **Rigorous benchmarking:** warm-up, repetition, interleaving, noise floors, medians and spread, inconclusive-result handling, and budgets derived from measured variance instead of arbitrary thresholds.
- **Honest by design:** never fabricates profiler or benchmark output; reports "not run" and "inconclusive" plainly.
- **Language modules:** Python, Rust, JavaScript/TypeScript, C/C++, Java, Go, C#, and a fallback for anything else.

## Guarded autonomy

The agent acts alone only on safe, reversible work and asks before anything riskier.

| Tier | Agent behavior | Examples |
|---|---|---|
| **GREEN** | Proceeds, then reports | Remove redundant computation, avoid needless allocations, replace a quadratic algorithm while preserving behavior, add a focused benchmark, refactor one local hot path |
| **AMBER** | Asks first | Concurrency architecture, substantial caching, numeric precision, important dependencies, runtime or compiler configuration, broad refactors, large memory-for-speed trades |
| **RED** | Explicit approval, never implied | Production stress tests, database schema changes, infrastructure changes, destructive actions, public API changes, disabling security or correctness checks |

When unsure, the agent chooses the higher tier. In headless runs it never performs AMBER or RED work; it writes a proposal. See [core/risk-classification.md](core/risk-classification.md).

## Architecture

`SKILL.md` is the router. It decides whether to engage, runs the 12-step loop, and points to the modules the situation needs. Modules are split by responsibility so agents load little and find the right thing:

- **core/** how to work: principles, profiling and optimization workflows, validation rules, risk tiers, monitoring, CI, review checklist.
- **profiling/** how to **find** problems, per resource.
- **patterns/** how to **fix** them, per kind of problem.
- **languages/** language-specific tools, pitfalls, and workflows.
- **benchmarks/** measurement design, statistics, regression detection, budgets, load testing, reporting.
- **adapters/** small, agent-specific install and activation guides. The core never depends on them.
- **templates/** baselines, results, proposals, reports, regression reports, and a performance ledger.
- **examples/** worked walk-throughs.
- **tests/** scenarios, acceptance criteria, validation guide, and a static validator.

### Directory structure

```
performance-engineer/
├── README.md
├── SKILL.md                      router and entry point
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SOURCES-AND-INTEGRATION.md    research and licence decisions
├── assets/
│   └── caliper.jpeg
├── core/                         9 modules
├── profiling/                    9 modules
├── languages/                    8 modules
├── benchmarks/                   6 modules
├── patterns/                     7 modules
├── adapters/                     5 guides
├── templates/                    6 templates
├── examples/                     5 examples
└── tests/                        scenarios, criteria, validation, validate_package.py
```

## Installation

Agents that support Agent Skills load a folder containing `SKILL.md`. **The folder must be named `performance-engineer`** (it must match the `name` in `SKILL.md`), even if your GitHub repository is called something else. Install the whole repository, not only `SKILL.md`.

```
git clone https://github.com/Jayfraggs/caliper.git <skills-location>/performance-engineer
```

| Agent | Project location | User location | Guide |
|---|---|---|---|
| Claude Code | `.claude/skills/performance-engineer/` | `~/.claude/skills/performance-engineer/` | [adapters/claude-code.md](adapters/claude-code.md) |
| OpenCode | `.opencode/skills/performance-engineer/` | `~/.config/opencode/skills/performance-engineer/` | [adapters/opencode.md](adapters/opencode.md) |
| OpenAI Codex | `.agents/skills/performance-engineer/` | `~/.agents/skills/performance-engineer/` | [adapters/codex.md](adapters/codex.md) |
| Gemini CLI | `.gemini/skills/performance-engineer/` | `~/.gemini/skills/performance-engineer/` | [adapters/gemini-cli.md](adapters/gemini-cli.md) |
| Other Markdown-based agents | project instruction file | n/a | [adapters/portable-agents.md](adapters/portable-agents.md) |

These locations were checked against official documentation in November 2026. Agents change quickly; each guide says how to re-verify.

### Supported agents and feature status

| Feature | Status |
|---|---|
| Skill discovery by description | Native in the four listed agents |
| Project instruction file for always-on rules | Native (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`) |
| Lifecycle hooks | Agent-dependent; **not shipped**, verify with each agent's docs |
| Scheduled and PR-time checks | Through CI, see [core/continuous-integration.md](core/continuous-integration.md) |
| Built-in profilers | Unavailable in agents; the skill uses your project's tools through the shell |

## Activation examples

Once installed, talk to the agent naturally, or name the skill.

```
Profile why parse_report is slow and propose a safe fix.
Use the performance-engineer skill to review this diff for performance regressions.
Our p99 latency doubled after the last release. Find the cause.
Memory climbs during nightly imports. Find out why.
Set up a benchmark baseline for the search function before we change it.
GPU utilization is 30% on inference. What is the bottleneck?
```

## Usage in practice

1. The agent inspects the stack and available tools ([stack-detection](core/stack-detection.md)).
2. It establishes a baseline, profiles the real bottleneck, and ranks candidates by impact, evidence, effort, risk, and maintenance cost.
3. It states a hypothesis, makes one small change, runs correctness checks, and benchmarks before versus after under equal conditions.
4. It decides on evidence: keep, revise, or revert. Within noise means **inconclusive**, never "improved".
5. It records the attempt in a ledger, updates the baseline, adds a guard, and reports with absolute and relative change.

Worked examples: [Python](examples/python-example.md), [Rust](examples/rust-example.md), [web](examples/web-example.md), [database approval flow](examples/database-example.md), [AI inference](examples/ai-inference-example.md).

## Continuous optimization

A skill cannot run in the background. Continuity comes from combining agent activation on performance-related work, a project instruction snippet ([adapters/portable-agents.md](adapters/portable-agents.md)), optional hooks, CI benchmark jobs, regression tests, scheduled checks, and your existing monitoring. The skill intervenes proportionately: it recognizes performance-sensitive changes, compares against the recorded baseline, and leaves cold or already-fast code alone. See [core/continuous-monitoring.md](core/continuous-monitoring.md).

## Tooling it knows how to use

The agent prefers your project's existing tools and asks before installing anything system-level. It does not require any of these.

| Area | Tools |
|---|---|
| CPU and system | Linux `perf`, flame graphs, Intel VTune, Instruments, Visual Studio Profiler, `py-spy`, `cProfile` |
| Memory | Memray, Scalene, `tracemalloc`, heaptrack, Valgrind |
| Benchmarking | hyperfine, Criterion.rs, pytest-benchmark, Google Benchmark, JMH, BenchmarkDotNet, `go test -bench` with benchstat |
| Load testing | k6, Locust, autocannon |
| Frontend | Lighthouse, Chrome DevTools, Web Vitals, bundle analyzers |
| GPU | NVIDIA Nsight Systems and Nsight Compute, framework profilers |
| Observability | OpenTelemetry, Prometheus, Grafana |

## Validation status

- **Static validation:** `python3 -B tests/validate_package.py` checks structure, frontmatter, links, hygiene, and scenario instruction coverage. Results are in [tests/validation-report.md](tests/validation-report.md).
- **Agent integration tests:** the ten scenarios in [tests/scenario-tests.md](tests/scenario-tests.md) have **not** been run against real agents in v1.0.0. Treat first runs as part of adopting the skill.

## Limitations

- Instructions guide an agent; they cannot guarantee behavior. Review its proposals, especially AMBER and RED ones.
- Agent adapter details can go stale; verify against official documentation.
- Measurement quality depends on your environment; noisy machines produce noisy evidence, which the skill treats honestly rather than hiding.
- No hook, plugin, or CI configuration is shipped, because schemas vary by agent version. Guidance is provided instead.
- Examples other than the Python one are structure demonstrations with placeholders instead of measurements.

## Related projects

Optional companions with deeper, platform-specific material (not bundled; see [SOURCES-AND-INTEGRATION.md](SOURCES-AND-INTEGRATION.md) for what was studied and why):

- Intel performance skills for x86 Linux: https://github.com/intel/intel-performance-skills
- Intel skills collection (Intel GPU and more): https://github.com/intel/skills
- Addy Osmani's agent skills (broader engineering lifecycle): https://github.com/addyosmani/agent-skills
- Vercel Labs agent skills (React and Vercel): https://github.com/vercel-labs/agent-skills

## Contributing

New language modules, profiling tools, benchmark workflows, and agent adapters are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Run the validator before opening a pull request.

## License

Original material is released under the [MIT License](LICENSE). The logo in `assets/` was supplied by the repository owner; see [SOURCES-AND-INTEGRATION.md](SOURCES-AND-INTEGRATION.md) for the licence note. No third-party text is included.
