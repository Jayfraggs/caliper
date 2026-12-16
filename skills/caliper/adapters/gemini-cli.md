# Adapter: Gemini CLI

> **Status: Documented** (checked against official docs `https://geminicli.com/docs/cli/skills/` and `https://geminicli.com/docs/cli/creating-skills/` on `2026-12-16`; not yet verified against a live Gemini CLI session).

## 1. Install

| Scope | Location |
|---|---|
| Workspace | `.gemini/skills/caliper/SKILL.md` (or `.agents/skills/caliper/SKILL.md`) |
| Global | `~/.gemini/skills/caliper/SKILL.md` |

```bash
# Linux / macOS
python3 scripts/install_skill.py .gemini/skills/caliper
```

```powershell
# Windows PowerShell
python scripts\install_skill.py .gemini\skills\caliper
```

## 2. Activation and Invocation

- Gemini CLI discovers skills in `.gemini/skills/` and `~/.gemini/skills/` automatically and activates them when a request matches `description` (or via `/skills` management commands).

## 3. Permissions Guidance

- Gemini CLI prompts for shell tool confirmation according to its tool-approval settings; `AMBER`/`RED` Caliper rules require explicit approval.

## 4. Capabilities Table

| Capability | Support |
|---|---|
| `SKILL.md` discovery | Native |
| `/skills` management | Native |
| `caliper` CLI execution | Needs configuration (`pip install caliper-perf`) |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-gemini-cli.md` in the repository root.
