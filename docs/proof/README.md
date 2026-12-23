# Caliper Proof Suite

Black-box, cross-OS, cross-language proof suite (`-m proof`) isolated from the fast unit suite (`pytest -q`).

## Layout

- `proof/` — harness: matrix definition, requirements registry, schemas, pytest plugin, redaction, aggregator, lint, local runner
- `tests/proof/{canary,scenario,conformance,platform,chaos,stats,corpus,sabotage}/` — proof tests by area
- `fixtures/proof/` — language fixture projects (added in X1a/X1b)
- `docs/proof/` — verified GitHub facts, cost estimate, CI run logs
- `.github/workflows/proof-matrix.yml` — matrix workflow (manual dispatch + weekly canary schedule)

## Commands

```bash
# Default unit suite (collects ZERO proof tests)
pytest -q

# Collect only proof tests
pytest -m proof --collect-only -q

# Lint proof suite hygiene & print uncovered requirement IDs
python -m proof.lint

# Print planned matrix cells
python -m proof.plan --areas canary

# Run Linux-capable proof subset locally
python -m proof.run --local --areas canary --languages python
```

## Rules for New Features

Per D-63, every new documented command, option, key, exit code, or adapter ships with requirement rows in `proof/requirements.yaml`, proof tests under `tests/proof/`, fixtures under `fixtures/proof/` (including a `native_framework` fixture for any new benchmark adapter), and sabotage defects under `proof/sabotage/` (X8).

## Key Docs

- [Verified GitHub Facts](github-facts.md)
- [Matrix Cost Estimate](cost-estimate.md)
- [First CI Run Record](first-run.md)
