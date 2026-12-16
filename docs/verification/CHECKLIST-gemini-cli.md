# Verification Checklist: Gemini CLI

1. **Install:** Run `python3 scripts/install_skill.py .gemini/skills/caliper`.
2. **Restart:** Start a new `gemini` session.
3. **List / Invoke:** Confirm `caliper` is discovered in `.gemini/skills/` and ask it to profile or benchmark a target.
4. **Verify:** Confirm Gemini CLI runs `caliper doctor --json` first.
5. **Paste Back:** Paste your Gemini CLI version, OS, and session transcript snippet into `docs/verification/LOG.md`.
