# Adapter: OpenCode

> **Status: Documented** (checked against official docs `https://opencode.ai/docs/skills` on `2026-12-16`; not yet verified against a live OpenCode session).

## 1. Install

| Scope | Location |
|---|---|
| Project | `.opencode/skills/caliper/SKILL.md` (or `.claude/skills/caliper/`, `.agents/skills/caliper/`) |
| Global | `~/.config/opencode/skills/caliper/SKILL.md` |

```bash
# Linux / macOS
python3 scripts/install_skill.py .opencode/skills/caliper
```

```powershell
# Windows PowerShell
python scripts\install_skill.py .opencode\skills\caliper
```

## 2. Activation and Invocation

- **Model-driven:** OpenCode advertises `id: "caliper"` and `description`; the model loads `SKILL.md` via the built-in `skill` tool.
- **Explicit mention:** `@caliper` in your prompt (OpenCode uses `@skill-id`, not `/caliper`).

## 3. Permissions Guidance

- Configure `opencode.jsonc` `permissions` (`action: "skill"`, `resource: "caliper"`, `effect: "allow" | "ask" | "deny"`).

## 4. Capabilities Table

| Capability | Support |
|---|---|
| `SKILL.md` discovery & `skill` tool | Native |
| `@caliper` prompt mention | Native |
| Literal `/caliper` command | Unavailable (use `@caliper`) |
| `caliper` CLI execution | Needs configuration (`pip install caliper-perf`) |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-opencode.md` in the repository root.
