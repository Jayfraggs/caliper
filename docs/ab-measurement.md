# Interleaved A/B Measurement (T4)

Interleaved A/B measurement alternates baseline (`A`) and candidate (`B`) in paired rounds inside one session so thermal drift and background load affect both sides alike.

## Core Helpers ([`ab.py`](../src/caliper/benchmarking/ab.py))

- `build_interleaved_schedule(rounds, seed=42)` — deterministic per-round coin flip (`A,B` or `B,A`) eliminating systematic position bias.
- `paired_bootstrap_ab(baseline_rounds, candidate_rounds, ...)` — computes per-round worsening percentage and a seeded paired bootstrap CI (`method: "paired_bootstrap_ab"`).
- `detached_ab_worktree(repo_root, ref, ab_id=..., side=...)` — checks out committed refs via `git worktree add --detach` under `.caliper/cache/worktrees/<ab_id>/<side>/` without touching the user's working tree, index, branch, or stashes, with guaranteed cleanup in `finally`.
- `cleanup_stale_ab_worktrees(repo_root)` — removes stale worktree directories strictly inside `.caliper/cache/worktrees/` and runs `git worktree prune`.

## Limits

- Interleaving cancels **slow drift** between rounds, but does **not** eliminate shared CPU/OS caches, build artifact differences, or CPU frequency scaling.
- Rounds are assumed roughly exchangeable.
