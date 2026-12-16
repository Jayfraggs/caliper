# Adapter: Claude Code

> **Status: Documented** (checked against official docs `https://code.claude.com/docs/en/skills` and `https://code.claude.com/docs/en/claude-directory` on `2026-12-16`; not yet verified against a live Claude Code session).

## 1. Install

| Scope | Location |
|---|---|
| Personal | `~/.claude/skills/caliper/SKILL.md` |
| Project | `.claude/skills/caliper/SKILL.md` |
| Plugin | `<plugin>/skills/caliper/SKILL.md` |

```bash
# Linux / macOS
python3 scripts/install_skill.py .claude/skills/caliper
# or personal: python3 scripts/install_skill.py ~/.claude/skills/caliper
```

```powershell
# Windows PowerShell
python scripts\install_skill.py .claude\skills\caliper
```

## 2. Activation and Invocation

- **Autonomous:** Claude Code loads `SKILL.md` when a prompt matches `description`.
- **Explicit slash command:** `/caliper` (Claude Code derives the slash command from the `caliper` folder name).

## 3. Permissions Guidance

- Claude Code prompts for bash tool execution according to its permission mode. Caliper's `AMBER`/`RED` rules still require explicit user approval before `caliper optimise approve`.

## 4. Capabilities Table

| Capability | Support |
|---|---|
| Native `SKILL.md` discovery & `/caliper` | Native |
| Supporting modules (`workflows/`, `core/`, `patterns/`) | Native |
| `caliper` CLI execution | Needs configuration (`pip install caliper-perf`) |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-claude-code.md` in the repository root.
