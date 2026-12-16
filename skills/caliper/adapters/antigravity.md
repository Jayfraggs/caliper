# Adapter: Google Antigravity

> **Status: Documented** (checked against official docs `https://antigravity.google/docs/skills/` on `2026-12-16`; not yet verified on a user Antigravity installation).

## 1. Install

Official Antigravity skill locations (App, CLI, and IDE):

| Scope | Location |
|---|---|
| Workspace (recommended) | `.agents/skills/caliper/SKILL.md` (legacy `.agent/skills/caliper/SKILL.md` also supported) |
| Global (App & IDE) | `~/.gemini/config/skills/caliper/SKILL.md` (legacy `~/.gemini/antigravity/skills/` also supported) |
| Global (cross-tool) | `~/.agents/skills/caliper/SKILL.md` |

```bash
# Linux / macOS (workspace or global)
python3 scripts/install_skill.py .agents/skills/caliper
# or global: python3 scripts/install_skill.py ~/.gemini/config/skills/caliper
```

```powershell
# Windows PowerShell
python scripts\install_skill.py .agents\skills\caliper
```

## 2. Activation and Invocation

- **Autonomous:** Antigravity discovers `name` and `description` on every turn and loads `SKILL.md` when performance/profiling/benchmarking is relevant.
- **Manual slash command:** Type `/caliper` in the Antigravity App or CLI prompt box (Antigravity automatically exposes skills as `/<skill-name>` unless `disable-slash-command: true`). No separate `.agent/workflows/` file is required.
- **Size limits:** `name <= 64` chars, `description <= 1024` chars, `SKILL.md` body `< 500` lines and `< 24 KB` (all satisfied by `skills/caliper/SKILL.md`).

## 3. Permissions Guidance

- Toolkit commands (`caliper ...`) run in Antigravity's terminal/sandbox; `AMBER`/`RED` actions in `caliper optimise` require explicit approval.

## 4. Capabilities Table

| Capability | Support |
|---|---|
| Native `SKILL.md` discovery & `/caliper` slash command | Native |
| Progressive disclosure (`workflows/`, `patterns/`, `core/`) | Native |
| Toolkit execution (`caliper` CLI) | Needs configuration (`pip install caliper-perf` in workspace/global env) |
| Remote session loading | Native when committed under `.agents/skills/caliper/` or uploaded in Customizations |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-antigravity.md` in the repository root.
