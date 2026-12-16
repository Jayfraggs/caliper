# Verification Checklist: OpenCode

1. **Install:** Run `python3 scripts/install_skill.py .opencode/skills/caliper`.
2. **Restart:** Start a new OpenCode session.
3. **Invoke:** Mention `@caliper` in your prompt (e.g. `@caliper Inspect this project and run a baseline`).
4. **Verify:** Confirm OpenCode loads `caliper` via the `skill` tool and runs `caliper doctor --json`.
5. **Paste Back:** Paste your OpenCode version, OS, and session transcript snippet into `docs/verification/LOG.md`.
