# Verification Checklist: OpenAI Codex

1. **Install:** Run `python3 scripts/install_skill.py .agents/skills/caliper`.
2. **Restart:** Start a new Codex session.
3. **Invoke:** Mention `$caliper` or ask Codex to use the `caliper` skill to benchmark a function.
4. **Verify:** Confirm Codex loads `SKILL.md` and runs `caliper doctor --json`.
5. **Paste Back:** Paste your Codex version, OS, and session transcript snippet into `docs/verification/LOG.md`.
