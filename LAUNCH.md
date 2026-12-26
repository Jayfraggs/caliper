# Launch Checklist (Android Browser — Desktop Site Mode)

Only the manual steps **you** must perform. Open Chrome (or your Android browser), tap **⋮ → Desktop site** so GitHub's full release UI and Marketplace banner are visible.

> **Before starting:** decide whether to launch **`v2.0.0`** (recommended — bump `src/caliper/__init__.py` from `2.0.0rc1` to `2.0.0` first) or **`v2.0.0rc1`** (pre-release).

1. **Confirm 2FA is enabled on GitHub** *(required to publish to Marketplace)*
   - Open `https://github.com/settings/security`
   - Confirm **Two-factor authentication** shows **Enabled**. Turn it on if not.

2. **Handle the existing empty Draft release**
   - Open `https://github.com/Jayfraggs/caliper/releases`
   - You currently have an untagged empty draft (created `2026-12-26`). Delete it (trash icon) so you don't publish the wrong draft.

3. **Review and merge the `marketplace-prep` PR into `main`**
   - Open `https://github.com/Jayfraggs/caliper/pulls`
   - Wait for CI checks to pass, then merge `marketplace-prep` into `main`.
   - *(If launching stable `v2.0.0`, first commit a bump of `src/caliper/__init__.py` to `__version__ = "2.0.0"`, update the version badge/lines in `README.md` and `SECURITY.md`, and merge that to `main`.)*

4. **Update repository description and topics**
   - Open `https://github.com/Jayfraggs/caliper` → tap the gear icon (⚙) next to **About**.
   - **Description** (paste exact):
     `Cross-platform performance regression gate, benchmarking CLI, and GitHub Action with deterministic PR summaries.`
   - **Topics** (paste one by one):
     `github-actions`, `performance`, `benchmarking`, `regression-testing`, `profiling`, `ci`, `python`, `developer-tools`
   - Tap **Save changes**.

5. **Open the Marketplace release draft from `action.yml`**
   - Open `https://github.com/Jayfraggs/caliper/blob/main/action.yml`
   - In the yellow/blue banner at the top ("You can publish this Action to the GitHub Marketplace"), tap **Draft a release**.

6. **Accept the GitHub Marketplace Developer Agreement** *(first-time only)*
   - If the **Publish this Action to the GitHub Marketplace** checkbox is disabled, tap the link **accept the GitHub Marketplace Developer Agreement** and accept it.

7. **Enable Marketplace publishing & check validation**
   - Tick **Publish this Action to the GitHub Marketplace**.
   - Confirm GitHub displays **"Everything looks good!"** (no red/yellow metadata warnings).

8. **Pick Marketplace categories**
   - **Primary Category:** `Testing`
   - **Another Category:** `Continuous integration` *(alternative: `Monitoring`)*

9. **Enter exact Release fields**
   - **Tag:** `v2.0.0` *(or `v2.0.0rc1` if publishing the RC as a pre-release)*
   - **Target:** `main`
   - **Release title:**
     `Caliper 2.0.0 — Performance Regression GitHub Action & V2 Toolkit`
     *(or `Caliper 2.0.0rc1 — Release Candidate`)*
   - **Description:** paste the **Draft Release Body** code block from [RELEASE_NOTES.md](RELEASE_NOTES.md).
   - **Pre-release checkbox:** **unchecked** for `v2.0.0`; **checked** for `v2.0.0rc1`.
   - **Set as the latest release:** **checked** for `v2.0.0`.

10. **Publish**
    - Scroll to the bottom and tap **Publish release**.

11. **Create the floating `v2` major tag** *(required for `uses: Jayfraggs/caliper@v2`)*
    - On Android without local git, open a quick terminal (Termux or GitHub Codespaces) on `Jayfraggs/caliper` and run:
      ```bash
      git checkout main && git pull --ff-only origin main
      git tag -fa v2 -m "Update v2 to v2.0.0"
      git push origin v2 --force
      ```
    - *(Do **not** create `v2` if you only published `v2.0.0rc1` and want `@v2` reserved for stable.)*

12. **Verify the live Marketplace listing**
    - Open `https://github.com/marketplace/actions/caliper-performance-regression`
    - Confirm the icon (`activity`, blue), description, categories, README rendering, logo image, and version tag appear correctly.

13. **Smoke-test `uses:` from a fresh scratch repository**
    - Create a temporary public repo (or use an existing test repo) and add `.github/workflows/caliper-test.yml`:
      ```yaml
      name: Test Caliper Action
      on: workflow_dispatch
      permissions:
        contents: read
      jobs:
        test:
          runs-on: ubuntu-latest
          steps:
            - uses: actions/checkout@v4
            - uses: Jayfraggs/caliper@v2
              with:
                policy: warning
      ```
    - Run it from the **Actions** tab (**Run workflow**) and confirm it installs Caliper from the action repo, emits `verdict=INCONCLUSIVE` (no baselines yet), writes the step summary, and uploads `caliper-regression-results`.
    - Delete the scratch repo when done.

14. **Optional post-launch hardening**
    - Enable **Private Vulnerability Reporting** under **Settings → Code security** (referenced in [SECURITY.md](SECURITY.md)).
    - Register `caliper-perf` on PyPI with Trusted Publishing (see [docs/release/RELEASING.md](docs/release/RELEASING.md)).
