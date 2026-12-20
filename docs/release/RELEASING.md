# Releasing Caliper

> **Status:** Workflow written and build verified locally. Publishing to PyPI has **not** been exercised.

## One-Time Setup (Maintainer)

1. **PyPI project & Trusted Publishing** *(UI paths may have changed)*:
   - Log in to PyPI and register `caliper-perf` (verified HTTP `404` / available on 2026-12-20; `caliper` is already taken).
   - Under **Your projects → caliper-perf → Publishing → Add a new pending publisher**:
     - Owner: `Jayfraggs`
     - Repository: `caliper`
     - Workflow: `release.yml`
     - Environment: `pypi`
2. **GitHub environment** *(UI paths may have changed)*:
   - Repository **Settings → Environments → New environment**: name it `pypi`.
   - Optionally add required reviewers before publishing.
3. **Private vulnerability reporting** *(UI paths may have changed)*:
   - Repository **Settings → Code security → Private vulnerability reporting → Enable**.

## Cutting a Release

```bash
# 1. Confirm version in src/caliper/__init__.py matches the tag
python3 -c "import sys; sys.path.insert(0, 'src'); import caliper; print(caliper.__version__)"

# 2. Tag locally (do this only after all required gates in docs/release/V2-GATES.md pass)
git tag -s v2.0.0rc1 -m "Caliper 2.0.0rc1"

# 3. Push the tag to trigger .github/workflows/release.yml
git push origin v2.0.0rc1
```

## Notes

- No PyPI API tokens or secrets are stored in the repository.
- Only bump `src/caliper/__init__.py` from `2.0.0rc1` to `2.0.0` once every required gate in [V2-GATES.md](V2-GATES.md) is `PASS` or explicitly accepted.
