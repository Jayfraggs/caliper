# Caliper Proof Pack

The proof suite (`proof/` and `tests/proof/`) verifies Caliper black-box across Ubuntu, macOS, and Windows against real 8-language fixtures, chaos tests, statistical pilots, drift canaries, and sabotage defects.

## Quick Commands

```bash
# Run the 13-rule publish gate against committed datasets
python3 -m proof.gate \
  --before docs/proof/data/before-1/609559b-d6c355e \
  --after docs/proof/data/after-v2/d6c355e-d6c355e \
  --site _site --check-git --check-github-api

# Build the static proof site in preview mode (never deploys)
python3 -m proof.site.build \
  --before docs/proof/data/before-1/609559b-d6c355e \
  --after docs/proof/data/after-v2/d6c355e-d6c355e/run-1 \
  --comparison docs/proof/data/after-v2/d6c355e-d6c355e/comparison.json \
  --out _site --preview
```

## Datasets

- **BEFORE-1:** `docs/proof/data/before-1/609559b-d6c355e/` (run `51955275614`)
- **AFTER-1/2/3:** `docs/proof/data/after-v2/d6c355e-d6c355e/run-{1,2,3}/` (runs `51955277994`, `51971604804`, `51955282904`)
- **Sabotage:** `docs/proof/data/after-v2/d6c355e-d6c355e/sabotage/` (run `51955270577`)
- **Stats:** `docs/proof/data/after-v2/d6c355e-d6c355e/stats/` (run `51955273188`)
- **Comparison:** `docs/proof/data/after-v2/d6c355e-d6c355e/comparison.json`
