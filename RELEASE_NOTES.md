# Release Notes (Draft)

> **Prepare-only artifact.** No tag or GitHub Release has been created. Version in `src/caliper/__init__.py` remains **`2.0.0rc1`** pending maintainer decision on remaining gates in [docs/release/V2-GATES.md](docs/release/V2-GATES.md).

## Proposed Tags

| Purpose | Tag | Notes |
| --- | --- | --- |
| **Recommended first Marketplace launch (stable)** | `v2.0.0` | **Requires bumping `src/caliper/__init__.py` to `"2.0.0"` first** and accepting/closing remaining `NOT VERIFIED` gates. |
| Pre-release option (no version bump) | `v2.0.0rc1` | Matches current `src/caliper/__init__.py` (`2.0.0rc1`). Mark GitHub Release as **pre-release**. Do **not** point `@v2` at a release candidate unless you explicitly want users on an RC. |
| Floating major tag | `v2` | Points to the latest stable `v2.x.y` release commit so users can reference `Jayfraggs/caliper@v2`. |

### How to create/move the floating `v2` tag (after publishing `v2.0.0`)

```bash
git checkout main
git pull --ff-only origin main
git tag -s v2.0.0 -m "Caliper 2.0.0"
git push origin v2.0.0

# Create or move the floating major tag
git tag -fa v2 -m "Update v2 to v2.0.0"
git push origin v2 --force
```

> Do not enable **Immutable releases** on GitHub if you plan to move the floating `v2` tag with a release attached (see GitHub Docs: *Using immutable releases and tags to manage your action's releases*). Keep `v2` as a plain Git tag, not a GitHub Release.

## Suggested Repository Metadata

- **Short description:**
  `Cross-platform performance regression gate, benchmarking CLI, and GitHub Action with deterministic PR summaries.`
- **Suggested topics:**
  `github-actions`, `performance`, `benchmarking`, `regression-testing`, `profiling`, `ci`, `python`, `developer-tools`

---

## Draft Release Title

`Caliper 2.0.0 — Performance Regression GitHub Action & V2 Toolkit`

*(If cutting the RC instead: `Caliper 2.0.0rc1 — Release Candidate`)*

## Draft Release Body (paste into GitHub Release description)

```markdown
Caliper evaluates benchmark regressions against stored baselines and writes deterministic GitHub step summaries (with optional sticky PR comments) — no PyPI install required.

### Quick Start (GitHub Action)

```yaml
- uses: actions/checkout@v4
- uses: Jayfraggs/caliper@v2
  with:
    mode: committed
    policy: warning
```

### Highlights

- **GitHub Marketplace Action (`Caliper Performance Regression`):** Composite action at repo root with `author` and `branding` metadata, SHA-pinned `node24` upstream actions (`setup-python@v7.1.0`, `upload-artifact@v7.0.2`, `github-script@v9.0.0`), and safe `env:`-based input handling.
- **No unpublished PyPI dependency:** Default `install-spec: ""` installs the exact Caliper commit referenced by the workflow (`@v2`, `@v2.0.0`, or commit SHA).
- **Clear failure handling:** Surfaces CLI JSON errors and unsupported `mode=ab` immediately with `verdict=ERROR` and propagates the real exit code.
- **V2 Python toolkit & portable skill:** Benchmarking, regression verdicts (`PASS`, `WARNING`, `FAIL`, `INCONCLUSIVE`, `BLOCKED`), profiling adapters, tamper-evident history chain, optional MCP server, and bundled Agent Skill (`caliper skill install`).

### Breaking / Notable Notes

- `mode=ab` and `base-ref` are **not** yet wired in `action.yml`. Passing `mode: ab` exits `2` with instructions to run `caliper benchmark ab` directly.
- `benchmarks` maps to `--benchmark` and accepts a **single** benchmark name (leave empty for `--all`).
- Shared GitHub-hosted runners are noisy; prefer `policy: warning` on shared runners and reserve `policy: fail` / `strict` for dedicated/self-hosted hardware.
- `caliper-perf` is **not yet published on PyPI** (HTTP 404). The Action works independently via `github.action_path`.
```
