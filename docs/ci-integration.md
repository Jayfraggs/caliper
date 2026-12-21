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
