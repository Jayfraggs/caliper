# Verification Checklist: Portable / Generic Markdown Agents

1. **Install:** Run `python3 scripts/install_skill.py .agents/skills/caliper` and add the `AGENTS.md` routing snippet.
2. **Invoke:** Ask the agent to optimize or profile a function.
3. **Verify:** Confirm it routes through `SKILL.md`, runs `caliper doctor --json` (or enters Manual mode if no shell/toolkit).
4. **Paste Back:** Paste your agent name/version, OS, and transcript snippet into `docs/verification/LOG.md`.
