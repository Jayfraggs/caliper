# Verification Checklist: Google Antigravity

1. **Install:** Run `python3 scripts/install_skill.py .agents/skills/caliper` (or `~/.gemini/config/skills/caliper`).
2. **Restart / Reload:** Start a new Antigravity conversation (or run `/skills reload` in Antigravity CLI).
3. **List / Discovery:** Confirm `caliper` appears in Customizations > Skills (App/IDE) or `/skills` (CLI).
4. **Invoke:** Type `/caliper Profile this function and check if it meets a 10% regression budget` (or ask naturally).
5. **Run Scenario:** Confirm the agent runs `caliper doctor --json` first and enters Toolkit mode (or Manual mode if `caliper` is absent).
6. **Paste Back:** Paste your Antigravity version, OS, skill list output, and the first 20 lines of the agent's response into `docs/verification/LOG.md`.
