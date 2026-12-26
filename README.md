<p align="center">
  <img src="assets/caliper.jpeg" alt="Hand-drawn sketch of a vernier caliper with the word caliper and Jayfraggs" width="560">
</p>

<h1 align="center">Caliper</h1>
<p align="center">A cross-platform, local-first performance engineering toolkit and portable coding-agent skill</p>

<p align="center">
  <a href="https://github.com/Jayfraggs/caliper/actions/workflows/tests.yml"><img src="https://github.com/Jayfraggs/caliper/actions/workflows/tests.yml/badge.svg?branch=main" alt="Tests"></a>
  <a href="https://github.com/Jayfraggs/caliper/actions/workflows/lint.yml"><img src="https://github.com/Jayfraggs/caliper/actions/workflows/lint.yml/badge.svg?branch=main" alt="Lint and Static Checks"></a>
  <a href="https://github.com/Jayfraggs/caliper/actions/workflows/docs.yml"><img src="https://github.com/Jayfraggs/caliper/actions/workflows/docs.yml/badge.svg?branch=main" alt="Docs Site"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/version-2.0.0rc1-blue" alt="Version 2.0.0rc1"></a>
  <a href="pyproject.toml"><img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green" alt="License: MIT"></a>
</p>

---

**Catch performance regressions on pull requests with statistical confidence, deterministic GitHub step summaries, and optional sticky PR comments — zero guesswork.**

## GitHub Action (`Jayfraggs/caliper@v2`)

> **Note:** `@v2` will point to the first `v2.x` release once published. Until then, pin to a commit SHA or tag from this repository (see [Versioning & pinning](#versioning--pinning)).

### Copy-paste usage

```yaml
- uses: Jayfraggs/caliper@v2
  with:
    policy: warning
```

### Inputs

| Input | Description | Required | Default |
| --- | --- | --- | --- |
| `python-version` | Python version for Caliper (requires `>=3.11`). | `false` | `"3.12"` |
| `install-spec` | Optional pip install spec override (e.g. `caliper-perf==2.0.0` or `.`). When empty, installs the exact Caliper commit referenced by this action. | `false` | `""` |
| `mode` | Baseline mode: `artifact` or `committed` (both evaluate `.caliper/` baselines present in `working-directory`). `ab` is **not** yet supported by this action (exits `2`). | `false` | `"artifact"` |
| `benchmarks` | Optional **single** benchmark name (maps to `--benchmark`; leave empty for `--all`). Do not pass a comma-separated list. | `false` | `""` |
| `policy` | Regression policy: `warning`, `fail`, or `strict` (maps to `--policy`). | `false` | `"warning"` |
| `budgets-path` | Optional path to a budgets YAML file (maps to `--budget`). | `false` | `""` |
| `base-ref` | Reserved for future `mode=ab` support (currently unused; emits a warning if set). | `false` | `""` |
| `comment` | Post/update a sticky PR comment (requires `pull-requests: write`). | `false` | `"false"` |
| `upload-artifacts` | Upload `caliper-regression.json` and `caliper-summary.md` artifacts. | `false` | `"true"` |
| `working-directory` | Project working directory containing `.caliper/`. | `false` | `"."` |

### Outputs

| Output | Description |
| --- | --- |
| `verdict` | Overall regression verdict: `PASS`, `WARNING`, `FAIL`, `INCONCLUSIVE`, `BLOCKED`, or `ERROR`. |
| `exit-code` | Exit code returned by `caliper regression` (`0` pass/warning, `2` invalid/unsupported args, `4` regression fail, `6` inconclusive under strict, `7` blocked). |
| `results-path` | Path to the emitted regression JSON file relative to the workspace root (empty when rejected before running Caliper). |

### Minimal workflow

```yaml
name: Performance Regression Check

on:
  pull_request:

permissions:
  contents: read

jobs:
  regression:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: Jayfraggs/caliper@v2
        with:
          mode: committed
          policy: warning
```

### Advanced workflow

```yaml
name: Performance Regression Gate

on:
  pull_request:
    paths:
      - "src/**"
      - "benchmarks/**"

permissions:
  contents: read
  pull-requests: write # Only needed when comment: "true"

jobs:
  regression:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Evaluate regressions against budget
        id: caliper
        uses: Jayfraggs/caliper@v2
        with:
          python-version: "3.12"
          mode: committed
          benchmarks: stats-core
          policy: fail
          budgets-path: budgets.yaml
          comment: "true"
          upload-artifacts: "true"
          working-directory: "."

      - name: Report verdict
        if: always()
        run: |
          echo "verdict=${{ steps.caliper.outputs.verdict }}"
          echo "exit-code=${{ steps.caliper.outputs.exit-code }}"
          echo "results-path=${{ steps.caliper.outputs.results-path }}"
```

> **Shared runner warning:** Standard GitHub-hosted runners exhibit CPU noise. Use `policy: warning` on shared runners, or run `policy: fail` / `strict` on dedicated/self-hosted hardware.

### Versioning & pinning

- **Floating major tag (`@v2`):** Receives compatible `v2.x` bug fixes and non-breaking updates.
- **Exact release tag (`@v2.0.0` / `@v2.0.0rc1`):** Reproducible release version; does not auto-update.
- **Full commit SHA (`@<40-char-sha>`):** Recommended for production and supply-chain hardening.
- By default (`install-spec: ""`), this action installs Caliper directly from the exact action commit you referenced — it does **not** depend on PyPI.

---

## Current status

- **Toolkit (`caliper-perf` `2.0.0rc1`, config schema `1.7`):** `init`, `inspect`, `integrations`, `benchmark` (`run`, `new`, `validate [--file]`, `ab`, `adapters`), `baseline`, `budget`, `calibrate`, `profile`, `compare`, `regression`, `optimise`, `history` (`events --verify`, `seal`, `trends`, `prune`, `reindex`), `report` (`--format github-md`), `explain`, `status`, `review`, `mcp`, `skill`, `validate [--checkpoint]`, `doctor`. Core suite runs on Linux, macOS, and Windows across Python `3.11`–`3.13` (see [docs/release/CI-RESULTS.md](docs/release/CI-RESULTS.md)).
- **Ecosystems & adapters:** Python (`cProfile`, `tracemalloc`, `py-spy`, `scalene`, `memray`, `pytest-benchmark`, `pyperf`), JS/TS (`node-cpuprof`, `node-heap-prof`, `benchmarkjs`, `node-protocol`, package-manager & TS runner detection), Java (`jmh`, `jfr`), C# (`benchmarkdotnet`, `dotnet-trace`), Go (`go-test-bench`, `go-pprof`), C/C++ (`google-benchmark`, `perf`, `valgrind`), Rust (`criterion`, `cargo-flamegraph`, `samply`, build-profile check), HTTP load (`autocannon`, `k6`, `locust`), and deterministic artifact sizes (`size`).
- **Agent Skill (`skills/caliper/`):** portable, Markdown-only skill bundled inside the wheel (`caliper skill install`) with static package validation (`29/29` checks).
- **Release readiness:** see [docs/release/V2-GATES.md](docs/release/V2-GATES.md) for verified vs `NOT VERIFIED` gates (live agent host checklists, real external profilers/benchmark tools, and PyPI publishing) and [docs/release/RELEASING.md](docs/release/RELEASING.md) for maintainer steps.

## Quick start (toolkit)

Requires Python 3.11+ (see [docs/installation.md](docs/installation.md) and [docs/cli-reference.md](docs/cli-reference.md)):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
caliper --version
caliper init
caliper inspect
caliper benchmark new --name smoke --command python3 --command -c --command pass
caliper benchmark --name smoke --warmup 0 --iterations 20 --save-baseline
caliper history trends --benchmark smoke
caliper report --kind summary
caliper validate
```

## What this is

**Caliper** teaches an AI coding agent to work like a performance engineer: find real bottlenecks with measurement, fix them with small reversible changes, prove the result, and keep it from regressing, **without sacrificing correctness**.

```
MEASURE -> DIAGNOSE -> HYPOTHESIZE -> OPTIMIZE -> VALIDATE -> RECORD -> MONITOR
```

## Guarded autonomy

The agent acts alone only on safe, reversible work and asks before anything riskier.

| Tier | Agent behavior | Examples |
|---|---|---|
| **GREEN** | Proceeds, then reports | Remove redundant computation, avoid needless allocations, replace a quadratic algorithm while preserving behavior, add a focused benchmark, refactor one local hot path |
| **AMBER** | Asks first | Concurrency architecture, substantial caching, numeric precision, important dependencies, runtime or compiler configuration, broad refactors, large memory-for-speed trades |
| **RED** | Explicit approval, never implied | Production stress tests, database schema changes, infrastructure changes, destructive actions, public API changes, disabling security or correctness checks |

When unsure, the agent chooses the higher tier. In headless runs it never performs AMBER or RED work; it writes a proposal. See [risk-classification.md](skills/caliper/core/risk-classification.md) and [docs/security-model.md](docs/security-model.md).

## Repository layout

```
caliper/
├── README.md
├── LICENSE
├── SECURITY.md
├── THIRD-PARTY-NOTICES.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SOURCES-AND-INTEGRATION.md
├── pyproject.toml
├── md2site.config.json
├── .github/workflows/            CI (tests, lint, docs) and release workflows
├── assets/
│   └── caliper.jpeg
├── src/caliper/                  V2 Python toolkit and CLI
├── tests/                        unit, integration, regression, and fixture tests
├── templates/                    benchmark and performance budget templates
├── skills/
│   └── caliper/                  self-contained Agent Skill (SKILL.md + modules)
├── docs/                         architecture, CLI reference, release gates, and V1 history
└── scripts/                      repository validation and install scripts
```

## Installing the skill

Agents that support Agent Skills load a folder named **`caliper`** containing `SKILL.md`. Clone the repository anywhere, then copy `skills/caliper` into your agent's skills directory:

```bash
# Linux / macOS
git clone https://github.com/Jayfraggs/caliper.git /tmp/caliper-repo
cp -R /tmp/caliper-repo/skills/caliper <skills-location>/caliper
```

```powershell
# Windows PowerShell
git clone https://github.com/Jayfraggs/caliper.git $env:TEMP\caliper-repo
Copy-Item -Recurse $env:TEMP\caliper-repo\skills\caliper <skills-location>\caliper
```

You can also symlink `skills/caliper` if you keep a local clone (on Windows, directory symlinks require Developer Mode or an elevated shell).

| Agent | Project location | User location | Status | Guide |
|---|---|---|---|---|
| Google Antigravity | `.agents/skills/caliper/` | `~/.gemini/config/skills/caliper/` | `Documented` | [antigravity.md](skills/caliper/adapters/antigravity.md) |
| Claude Code | `.claude/skills/caliper/` | `~/.claude/skills/caliper/` | `Documented` | [claude-code.md](skills/caliper/adapters/claude-code.md) |
| OpenCode | `.opencode/skills/caliper/` | `~/.config/opencode/skills/caliper/` | `Documented` | [opencode.md](skills/caliper/adapters/opencode.md) |
| OpenAI Codex | `.agents/skills/caliper/` | `~/.agents/skills/caliper/` | `Documented` | [codex.md](skills/caliper/adapters/codex.md) |
| Gemini CLI | `.gemini/skills/caliper/` | `~/.gemini/skills/caliper/` | `Documented` | [gemini-cli.md](skills/caliper/adapters/gemini-cli.md) |
| Other Markdown-based agents | project instruction file | n/a | `Documented` | [portable-agents.md](skills/caliper/adapters/portable-agents.md) |

All 6 adapter guides are currently **Documented** (checked against official docs on `2026-12-16`; awaiting user verification via [docs/verification/LOG.md](docs/verification/LOG.md)).

## Activation examples

Once installed, talk to the agent naturally, or invoke `/caliper`:

```
Profile why parse_report is slow and propose a safe fix.
Use /caliper to review this diff for performance regressions.
Our p99 latency doubled after the last release. Find the cause.
Memory climbs during nightly imports. Find out why.
Set up a benchmark baseline for the search function before we change it.
GPU utilization is 30% on inference. What is the bottleneck?
```

## Worked examples

- [Python](skills/caliper/examples/python-example.md)
- [Rust](skills/caliper/examples/rust-example.md)
- [Web](skills/caliper/examples/web-example.md)
- [Database approval flow](skills/caliper/examples/database-example.md)
- [AI inference](skills/caliper/examples/ai-inference-example.md)

## Documentation site (`md2site`)

The `docs/` directory builds as a static, offline-capable HTML site with [md2site](https://github.com/Jayfraggs/md2site) using [md2site.config.json](md2site.config.json):

```bash
pip install "git+https://github.com/Jayfraggs/md2site.git"
md2site build docs --config md2site.config.json --strict
```

Built automatically in `.github/workflows/docs.yml` (output written to `_site/`, git-ignored).

Key guides: [profiler-integrations.md](docs/profiler-integrations.md) · [profile-interpretation.md](docs/profile-interpretation.md) · [performance-analysis.md](docs/performance-analysis.md) · [performance-budgets.md](docs/performance-budgets.md) · [statistical-methodology.md](docs/statistical-methodology.md) · [ci-integration.md](docs/ci-integration.md) · [v2-foundation-audit.md](docs/audits/v2-foundation-audit.md) · [profiling-regression-audit.md](docs/audits/profiling-regression-audit.md).

## Validation status

- **Cross-platform CI:** Linux, macOS, and Windows × Python `3.11`, `3.12`, `3.13`, plus minimum-dependency Linux job ([docs/release/CI-RESULTS.md](docs/release/CI-RESULTS.md)).
- **Static skill validation:** `python3 -B skills/caliper/tests/validate_package.py` checks skill structure, frontmatter, links, hygiene, and scenario instruction coverage. Results are in [validation-report.md](skills/caliper/tests/validation-report.md).
- **Repository doc & identity checks:** `python3 scripts/check_repo_docs.py` and `python3 scripts/check_identity.py`.
- **Security & notices:** [SECURITY.md](SECURITY.md), [docs/security-model.md](docs/security-model.md), and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
- **Agent integration tests:** live host invocation across the 6 adapters remains `NOT VERIFIED` until run via [docs/verification/LOG.md](docs/verification/LOG.md).
