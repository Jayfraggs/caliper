# Skill Installation (`caliper skill`)

The Caliper Agent Skill (`skills/caliper/`) is bundled into the wheel under `caliper/_skill/` (via Hatch `force-include` in `pyproject.toml`), so `pip install caliper-perf` users can install it without cloning the repository.

## Commands

```bash
caliper skill list [--json]
caliper skill install --agent claude-code [--scope project|user] [--path DIR] [--link] [--dry-run] [--force] [--json]
caliper skill status --agent claude-code [--scope project|user] [--path DIR] [--json]
caliper skill uninstall --agent claude-code [--scope project|user] [--path DIR] [--dry-run] [--json]
```

## Safety & Ambiguity Rules

- All target statuses are currently **`documented`** (not live-verified in this environment); verify using the matching checklist under `docs/verification/`.
- Ambiguous targets (currently `antigravity`: `.agents/skills` vs `.agent/skills`) refuse to guess and require `--path DIR`.
- Copy installs write `.caliper-installed.json` containing SHA-256 hashes of every installed file.
- `install` refuses to overwrite an existing directory without `--force` (which creates a timestamped sibling backup first).
- `uninstall` refuses to delete directories without a marker file or with modified contents (`ExitCode.SAFETY_BLOCKED = 7`).
- `--link` creates a symlink and falls back to copy with a warning if symlinks are not permitted.
