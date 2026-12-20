# P10 Report: Hardening, CI, and Release Readiness

- **Branch:** `v2/p10` (branched from verified `v2/p9b` at `3c93c6e6a966b90dcd9fb37a4dc1e10ea25c3d20`)
- **Version:** `2.0.0rc1` (intentionally kept at `rc1`; see [V2-GATES.md](../../release/V2-GATES.md))

## Summary of Work

1. **Cross-platform CI verified on `v2/p9b` (`3c93c6e`):**
   - `Lint and Static Checks` run `50610564380`: **PASS**
   - `Tests` run `50610564372` (`ubuntu-latest`, `macos-latest`, `windows-latest` × Python `3.11`, `3.12`, `3.13`, plus `ubuntu-latest / Python 3.11 (minimum dependencies)`): **10/10 PASS**
   - Recorded in [CI-RESULTS.md](../../release/CI-RESULTS.md).
2. **`md2site` static documentation site configured:**
   - Added `md2site.config.json`, ignored `_site/` in `.gitignore`, and added `.github/workflows/docs.yml`.
   - Verified locally: `md2site build docs --config md2site.config.json --strict` built `50` pages with `0 errors, 0 warnings`.
3. **Packaging & PyPI name check (D-05):**
   - Confirmed `caliper-perf` returns HTTP `404` on PyPI (available); `caliper` returns HTTP `200` (taken).
   - Built `caliper_perf-2.0.0rc1-py3-none-any.whl` (`97` files, `py.typed: True`) and `caliper_perf-2.0.0rc1.tar.gz`.
   - Installed wheel into a clean temporary venv (`/tmp/caliper-clean-venv`) and verified `caliper --version` (`caliper 2.0.0rc1`) and `caliper --project /tmp doctor --json`.
4. **Release workflow, security, and notices:**
   - Added `.github/workflows/release.yml` (tag-gated PyPI Trusted Publishing, no secrets).
   - Added `docs/release/RELEASING.md`, `SECURITY.md`, `docs/security-model.md`, `THIRD-PARTY-NOTICES.md`.
   - All 4 workflow YAML files parse cleanly via `yaml.safe_load`.
   - Secrets scan across `git ls-files`: `NO_SECRETS_FOUND`.
   - Network import scan across `src/caliper/`: zero outbound network imports (only string literal `"aiohttp"` in `_PYTHON_FRAMEWORKS`).
5. **Release gate table:**
   - Created [V2-GATES.md](../../release/V2-GATES.md) with honest `PASS` / `NOT VERIFIED` / `DEFERRED` statuses.

## What Only You Can Do

1. **Review and push `v2/p10`** if satisfied with the release-readiness commits (and merge `v2/p9b` / `v2/p10` into `main` when ready).
2. **Register `caliper-perf` and Trusted Publishing on PyPI** *(UI paths may have changed)*: add pending publisher for `Jayfraggs/caliper`, workflow `release.yml`, environment `pypi`.
3. **Create GitHub environment `pypi`** under **Settings → Environments**.
4. **Enable Private Vulnerability Reporting** under **Settings → Code security**.
5. **Run `twine check dist/*`** (or trigger `.github/workflows/release.yml` via `workflow_dispatch`).
6. **Verify agent adapters** on each host you care about using the checklists in `docs/verification/`.
7. **Bump version to `2.0.0` and push a signed tag** only after required `NOT VERIFIED` gates are closed or explicitly accepted.
