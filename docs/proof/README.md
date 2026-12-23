# Caliper Proof Pack

The proof suite (`proof/` and `tests/proof/`) verifies Caliper black-box across Ubuntu, macOS, and Windows against real 8-language fixtures, chaos tests, statistical pilots, drift canaries, and sabotage defects.

## Quick Commands

```bash
# Run the 13-rule publish gate against committed datasets
python3 -m proof.gate \
  --before docs/proof/data/before/609559b-609559b \
  --after docs/proof/data/after/7101b01-609559b \
  --site _site --check-git --check-github-api

# Build the static proof site in preview mode (never deploys)
python3 -m proof.site.build \
  --before docs/proof/data/before/609559b-609559b \
  --after docs/proof/data/after/7101b01-609559b \
  --comparison docs/proof/data/after/7101b01-609559b/comparison.json \
  --out _site --preview
```

## Datasets

- **BEFORE:** `docs/proof/data/before/609559b-609559b/` (run `51432478884`)
- **AFTER-1:** `docs/proof/data/after/7101b01-609559b/run-1/` (run `51446298375`)
- **Comparison:** `docs/proof/data/after/7101b01-609559b/comparison.json`
