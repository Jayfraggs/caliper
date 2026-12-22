# `caliper review`: Performance Review of a Git Diff (I4)

Read-only command that joins a Git diff against stored Caliper **evidence** (profiles, benchmark definitions, experiment history) and **heuristics** (conservative risk signals via `caliper.experiments.risk`).

## Usage

```bash
caliper review
caliper review --base main --head WORKTREE --json
caliper review --base HEAD~1 --head HEAD --fail-on-risk red
```

- **JSON schema:** `caliper.review/1`.
- **Exit codes:** `0` normally (informational), `7` when `--fail-on-risk red` and `risk_tier == "RED"`, `8` when Git is unavailable or the directory is not a repository.
- **Honest scope:** Keeps `evidence` and `heuristic` labels separate; lists files with no stored evidence explicitly; never claims a diff is faster, slower, or performance-neutral.
