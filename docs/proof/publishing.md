# Publishing the Caliper Proof Site

Publication is strictly manual, gated by `proof/gate.py` (13 rules), and protected by the `github-pages` environment.

## Pre-Publish Setup (Repository Owner)

1. In GitHub Settings → **Pages**, set Source to **GitHub Actions**.
2. In GitHub Settings → **Environments → `github-pages`**, add a **Required reviewer** so deployments wait for explicit human approval.
3. Run `proof-preview.yml` first to inspect the generated `_site` artifact (`PREVIEW: gate not passed` banner).
4. Once `proof/gate.py` exits `0` on `K = 3` consecutive green AFTER runs, dispatch `proof-publish.yml` manually.
5. After deployment succeeds, add the live Pages URL link to `README.md`.

**Nothing deploys on push, pull request, or schedule.**
