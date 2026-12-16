<p align="center">
  <img src="assets/caliper.jpeg" alt="Hand-drawn sketch of a vernier caliper with the word caliper and Jayfraggs" width="560">
</p>

<h1 align="center">Caliper</h1>
<p align="center">A portable, guarded-autonomy performance engineering skill and planned V2 measurement toolkit</p>
<p align="center">Skill v1.0.0 (MIT licensed, Markdown only) - V2 Python toolkit planned</p>

---

## Current status

- **Available today:** the **Caliper** Agent Skill in [skills/caliper/](skills/caliper/SKILL.md) (Markdown-only, zero runtime dependencies) and the **V2 Python toolkit** `2.0.0rc1` (`init`, `inspect`, `integrations`, `benchmark`, `baseline`, `profile`, `compare`, `regression`, `optimise`, `history`, `report`, `validate`, `doctor`).
- **Planned (P10):** final hardening and release. See [docs/ROADMAP.md](docs/ROADMAP.md).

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

When unsure, the agent chooses the higher tier. In headless runs it never performs AMBER or RED work; it writes a proposal. See [risk-classification.md](skills/caliper/core/risk-classification.md).

## Repository layout

```
caliper/
├── README.md
├── LICENSE
├── CHANGELOG.md
├── CONTRIBUTING.md
├── SOURCES-AND-INTEGRATION.md
├── assets/
│   └── caliper.jpeg
├── skills/
│   └── caliper/                  self-contained Agent Skill (SKILL.md + modules)
├── docs/                         V2 architecture, roadmap, audits, and V1 history
└── scripts/                      repository validation scripts
```

## Installing the skill

Agents that support Agent Skills load a folder named **`caliper`** containing `SKILL.md`. Because this repository also holds documentation and the planned V2 toolkit, clone the repository anywhere, then copy `skills/caliper` into your agent's skills directory:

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

## Validation status

- **Static skill validation:** `python3 -B skills/caliper/tests/validate_package.py` checks skill structure, frontmatter, links, hygiene, and scenario instruction coverage. Results are in [validation-report.md](skills/caliper/tests/validation-report.md).
- **Repository doc & identity checks:** `python3 scripts/check_repo_docs.py` and `python3 scripts/check_identity.py`.
- **Agent integration tests:** the ten scenarios in [scenario-tests.md](skills/caliper/tests/scenario-tests.md) have **not** been run against real coding agents yet.
