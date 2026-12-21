# CI Integration

Use `caliper regression` in CI to evaluate stored benchmark runs against baselines without automatically executing benchmarks (pass `--run` only when intended).

## Policies & Exit Codes

See [regression-detection.md](regression-detection.md#3-policies--exit-codes) for the full matrix:
- `--policy warning`: reports verdicts; exits `0` unless `BLOCKED` (`7`). Recommended for shared CI runners.
- `--policy fail`: exits `4` on `FAIL`, `7` on `BLOCKED`.
- `--policy strict` (or `--strict`): exits `4` on `FAIL`, `6` on `INCONCLUSIVE`, `7` on `BLOCKED`.

## GitHub Actions Example

```yaml
- name: Evaluate performance regressions
  run: |
    caliper regression --all --policy warning --json > regression.json
```

> **Shared runner guidance:** Standard GitHub-hosted runners exhibit noisy-neighbor CPU variance. Prefer `--policy warning` on shared runners, or pin `--policy fail` / `--strict` to dedicated self-hosted runners.

Every run persists `.caliper/regressions/<comparison_id>.json` (unless `--no-save`). Query past verdicts with `caliper history regressions --json`.

## Composite GitHub Action (`action.yml`)

Use [action.yml](../action.yml) (see inactive example in [docs/examples/caliper-regression.yml](examples/caliper-regression.yml)). Render a PR/step summary directly with:

```bash
caliper report --kind comparison --latest --format github-md
```

### Baseline Modes in CI

1. **`artifact`:** default-branch workflow uploads `.caliper/baselines/`; PR jobs download it (runner hardware changes can invalidate comparisons — environment comparability flags this).
2. **`committed`:** commit selected baseline records under `.caliper/baselines/` (keep paths relative, no home directories or secrets).
3. **`ab`:** interleaved A/B in a single job once `T4` lands (preferred to eliminate cross-run drift).

### Permissions & Pinning

- `contents: read` is sufficient for step summaries (`$GITHUB_STEP_SUMMARY`) and artifact uploads.
- `comment: "true"` requires `pull-requests: write`; forked/read-only PRs fall back cleanly to the step summary.
- For production use, pin third-party actions to full commit SHAs.
