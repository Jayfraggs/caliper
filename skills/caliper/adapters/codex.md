# Adapter: OpenAI Codex

> **Status: Documented** (checked against official docs `https://github.com/openai/codex/blob/main/docs/skills.md` and `https://developers.openai.com/codex/learn/best-practices` on `2026-12-16`; not yet verified against a live Codex session).

## 1. Install

| Scope | Location |
|---|---|
| Project | `.agents/skills/caliper/SKILL.md` |
| User | `~/.agents/skills/caliper/SKILL.md` |

```bash
# Linux / macOS
python3 scripts/install_skill.py .agents/skills/caliper
```

```powershell
# Windows PowerShell
python scripts\install_skill.py .agents\skills\caliper
```

## 2. Activation and Invocation

- Codex reads `name` and `description` during skill selection and loads `SKILL.md` on demand when relevant, or when mentioned explicitly (e.g. `$caliper` or asking to use the `caliper` skill).

## 3. Permissions Guidance

- Codex's sandbox/approval policy governs shell commands (`caliper ...`). `AMBER`/`RED` Caliper tiers still require explicit user approval.

## 4. Capabilities Table

| Capability | Support |
|---|---|
| `SKILL.md` progressive disclosure | Native |
| `$caliper` / explicit skill mention | Native |
| `caliper` CLI execution | Needs configuration (`pip install caliper-perf`) |

## 5. Verification Checklist

Run `docs/verification/CHECKLIST-codex.md` in the repository root.
