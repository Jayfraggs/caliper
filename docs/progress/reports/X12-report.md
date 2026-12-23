# X12 Report — Proof Site, Publish Gate & Workflows

- **Verdict:** **PASS (tooling & local preview complete; publish gate honestly refuses to deploy until `K=3` green runs + sabotage + stats are met)**
- **Branch:** `proof/x12` (branched from `proof/x11` at `3b08058`, which includes the Windows byte-0 `msvcrt.locking` and live-PID orphan cleanup fixes)
- **Windows-fix CI:** [`51453345971`](https://github.com/Jayfraggs/caliper/actions/runs/51453345971) (`conformance,chaos` across Linux/macOS/Windows, running/pending)

## Deliverables

1. **Publish Gate (`proof/gate.py`, stdlib only):** Implements all 13 rules (integrity, completeness, zero red, repetition `K>=3`, requirement coverage, surface coverage, sabotage, statistics, before/after consistency, GitHub API provenance, freshness, privacy/external-resource scan, honesty page).
2. **Static Proof Site Generator (`proof/site/build.py`, stdlib only):** Deterministically builds all 12 mobile-friendly, accessible HTML pages with inline SVG charts, zero JavaScript, zero external resource loads, privacy checks, and `PREVIEW: gate not passed` banner mode.
3. **Workflows:**
   - `.github/workflows/proof-preview.yml` — manual `workflow_dispatch`, preview artifact only, never deploys.
   - `.github/workflows/proof-publish.yml` — manual `workflow_dispatch` only, `gate` → `build` → `deploy` (`github-pages` environment, least-privilege `permissions`, pinned SHAs).
4. **Unit Tests:** `tests/proof/gate/test_gate_and_site.py` — **`6 passed in 0.15s`**.
5. **Docs:** `docs/proof/README.md`, `docs/proof/publishing.md`.

## Real-Dataset Gate Output

- **Passed (5/13):** `1:integrity`, `2:completeness`, `6:surface_coverage`, `12:privacy`, `13:honesty_page`.
- **Failed (8/13 — honest to-do list):**
  - `3:zero_red` (`84` red records; Windows-fix CI `51453345971` in flight for 3 of them)
  - `4:repetition` (`1` AFTER run; need `K >= 3`)
  - `5:requirement_coverage` (requirements tied to remaining failing tests)
  - `7:sabotage` (not yet run on AFTER product)
  - `8:statistics` (pre-registered stats verification not yet attached)
  - `9:before_after_consistency` (`1` `ENV_INFRA` JS oracle runner-noise flip)
  - `10:provenance` (run with `--check-github-api`)
  - `11:freshness` (`src/caliper/storage/{json_storage,locking}.py` changed since `7101b01`)
