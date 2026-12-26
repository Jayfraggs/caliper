# Caliper Proof Pack

The proof suite (`proof/` and `tests/proof/`) verifies Caliper black-box across Ubuntu, macOS, and Windows against real 8-language fixtures, chaos tests, statistical pilots, drift canaries, and sabotage defects.

## Quick Commands

```bash
# Run the 13-rule publish gate against committed datasets
python3 -m proof.gate \
  --before docs/proof/data/before-1/609559b-2bed314 \
  --after docs/proof/data/after-v2/2bed314-2bed314 \
  --site _site --check-git --check-github-api

# Build the static proof site in preview mode (never deploys)
python3 -m proof.site.build \
  --before docs/proof/data/before-1/609559b-2bed314 \
  --after docs/proof/data/after-v2/2bed314-2bed314/run-1 \
  --comparison docs/proof/data/after-v2/2bed314-2bed314/comparison.json \
  --out _site --preview
```

## Datasets

- **BEFORE-1:** `docs/proof/data/before-1/609559b-2bed314/` (run `51926331117`)
- **AFTER-1/2/3:** `docs/proof/data/after-v2/2bed314-2bed314/run-{1,2,3}/` (runs `51926333498`, `51926335937`, `51926338357`)
- **Sabotage:** `docs/proof/data/after-v2/2bed314-2bed314/sabotage/` (run `51926325549`)
- **Stats:** `docs/proof/data/after-v2/2bed314-2bed314/stats/` (run `51926328337`)
- **Comparison:** `docs/proof/data/after-v2/2bed314-2bed314/comparison.json`
