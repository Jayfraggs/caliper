# Agent Integration Guide

Caliper ships as a self-contained Agent Skill (`skills/caliper/`) compatible with agents that implement `SKILL.md` discovery or project instruction files.

## Installing the Skill

Use the stdlib-only installer `scripts/install_skill.py` (supports `--link` and `--force`):

```bash
python3 scripts/install_skill.py <destination>/caliper
```

## Supported Agents & Verification Status

> **Honest status:** All 6 adapters were updated against current official documentation on `2026-12-16` and are currently **Documented** (awaiting user session transcripts in `docs/verification/LOG.md`).

| Agent | Project Path | Invocation | Official Docs Checked (`2026-12-16`) | Status | Checklist |
|---|---|---|---|---|---|
| Google Antigravity | `.agents/skills/caliper/` (legacy `.agent/skills/`) | Autonomous or `/caliper` | `https://antigravity.google/docs/skills/` | `Documented` | [CHECKLIST-antigravity.md](verification/CHECKLIST-antigravity.md) |
| Claude Code | `.claude/skills/caliper/` | Autonomous or `/caliper` | `https://code.claude.com/docs/en/skills` | `Documented` | [CHECKLIST-claude-code.md](verification/CHECKLIST-claude-code.md) |
| OpenCode | `.opencode/skills/caliper/` | `skill` tool or `@caliper` | `https://opencode.ai/docs/skills` | `Documented` | [CHECKLIST-opencode.md](verification/CHECKLIST-opencode.md) |
| OpenAI Codex | `.agents/skills/caliper/` | Autonomous or `$caliper` | `https://developers.openai.com/codex/learn/best-practices` | `Documented` | [CHECKLIST-codex.md](verification/CHECKLIST-codex.md) |
| Gemini CLI | `.gemini/skills/caliper/` | Autonomous or `/skills` | `https://geminicli.com/docs/cli/skills/` | `Documented` | [CHECKLIST-gemini-cli.md](verification/CHECKLIST-gemini-cli.md) |
| Portable / Generic | `.agents/skills/caliper/` + `AGENTS.md` | Prompt routing | — | `Documented` | [CHECKLIST-portable-agents.md](verification/CHECKLIST-portable-agents.md) |
