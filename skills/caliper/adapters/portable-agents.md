# Adapter: Portable / Generic Markdown Agents

> **Status: Documented** (checked `2026-12-16`; works with any agent that reads `SKILL.md` or project instruction files).

## 1. Install

Copy `skills/caliper` into your agent's skill directory, or reference `skills/caliper/SKILL.md` from `AGENTS.md`:

```bash
python3 scripts/install_skill.py .agents/skills/caliper
```

## 2. Activation and Invocation

Add this snippet to `AGENTS.md` (or your agent's project instructions file):

```markdown
For performance, profiling, benchmarking, latency, memory, or regression tasks, load and follow `skills/caliper/SKILL.md`. Run `caliper doctor --json` first to determine Toolkit mode vs Manual mode.
```

## 3. Permissions Guidance

- If the host agent has no shell access, Caliper runs in **Manual mode** and labels all guidance as qualitative estimates.

## 4. Capabilities Table

| Capability | Support |
|---|---|
| `SKILL.md` + `AGENTS.md` routing | Native |
| Toolkit mode (`caliper` CLI) | Needs configuration (shell access + `pip install caliper-perf`) |
| Manual mode fallback | Native |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-portable-agents.md` in the repository root.

Other adapters: [Antigravity](antigravity.md) | [Claude Code](claude-code.md) | [OpenCode](opencode.md) | [Codex](codex.md) | [Gemini CLI](gemini-cli.md).
