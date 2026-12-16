# Verification Checklist: Claude Code

1. **Install:** Run `python3 scripts/install_skill.py .claude/skills/caliper` (or `~/.claude/skills/caliper`).
2. **Restart:** Start a new `claude` session.
3. **Invoke:** Run `/caliper Profile this endpoint and establish a baseline`.
4. **Verify:** Confirm Claude loads `SKILL.md`, runs `caliper doctor --json`, and cites real CLI JSON output.
5. **Paste Back:** Paste your Claude Code version, OS, and session transcript snippet into `docs/verification/LOG.md`.
