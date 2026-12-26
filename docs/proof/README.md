# Caliper Proof Pack

The proof suite (`proof/` and `tests/proof/`) verifies Caliper black-box across Ubuntu, macOS, and Windows against real 8-language fixtures, chaos tests, statistical pilots, drift canaries, and sabotage defects.

## Quick Commands

```bash
# Run the 13-rule publish gate against committed datasets
python3 -m proof.gate \
  --before docs/proof/data/before-1/609559b-c7e1734 \
  --after docs/proof/data/after-v2/c7e1734-c7e1734 \
  --site _site --check-git --check-github-api

# Build the static proof site in preview mode (never deploys)
python3 -m proof.site.build \
  --before docs/proof/data/before-1/609559b-c7e1734 \
  --after docs/proof/data/after-v2/c7e1734-c7e1734/run-1 \
  --comparison docs/proof/data/after-v2/c7e1734-c7e1734/comparison.json \
  --out _site --preview
```

## Datasets

- **BEFORE-1:** `docs/proof/data/before-1/609559b-c7e1734/` (run `51979673032`)
- **AFTER-1/2/3:** `docs/proof/data/after-v2/c7e1734-c7e1734/run-{1,2,3}/` (runs `51979676195`, `51979679266`, `51979682272`)
- **Sabotage:** `docs/proof/data/after-v2/c7e1734-c7e1734/sabotage/` (run `51979666387`)
- **Stats:** `docs/proof/data/after-v2/c7e1734-c7e1734/stats/` (run `51979669977`)
- **Comparison:** `docs/proof/data/after-v2/c7e1734-c7e1734/comparison.json`
