# Verified GitHub Facts for Caliper Proof Matrix

**Verified date:** `2026-12-23`  
**Repository checked:** `Jayfraggs/caliper` — **`PUBLIC`** (`gh repo view Jayfraggs/caliper --json visibility,isPrivate`)

All facts below were checked against official GitHub documentation or the live GitHub REST API via `gh api` on `2026-12-23`.

## 1. Standard GitHub-hosted Runner Labels & Specs

Source: [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)

### Public repositories (free & unlimited on standard runners)

| OS | CPU | RAM | SSD | Architecture | Documented Workflow Labels |
| --- | --- | --- | --- | --- | --- |
| Linux | 1 | 5 GB | 14 GB | x64 | `ubuntu-slim` (container, 15-min max, unprivileged) |
| Linux | 4 | 16 GB | 14 GB | x64 | `ubuntu-latest`, `ubuntu-24.04`, `ubuntu-22.04`, `ubuntu-26.04` |
| Linux | 4 | 16 GB | 14 GB | arm64 | `ubuntu-24.04-arm`, `ubuntu-22.04-arm`, `ubuntu-26.04-arm` |
| Windows | 4 | 16 GB | 14 GB | x64 | `windows-latest`, `windows-2025`, `windows-2025-vs2026`, `windows-2022` |
| Windows | 4 | 16 GB | 14 GB | arm64 | `windows-11-arm`, `windows-11-vs2026-arm` |
| macOS | 4 | 14 GB | 14 GB | Intel | `macos-15-intel`, `macos-26-intel` |
| macOS | 3 (M1) | 7 GB | 14 GB | arm64 | `macos-latest`, `macos-15`, `macos-26`, `xcode-27` |

**Choice for `proof/matrix.yaml`:**
- **Gating (pinned labels):** `ubuntu-24.04` (linux/x64), `windows-2025` (windows/x64), `macos-15` (macos/arm64).
- **Canary (non-gating):** `ubuntu-24.04-arm` (linux/arm64), `macos-15-intel` (macos/x64), `windows-11-arm` (windows/arm64), plus floating `ubuntu-latest` and `windows-latest`.

## 2. Billing & Cost

Sources:
- [GitHub-hosted runners reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [Actions runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing)
- [Actions limits](https://docs.github.com/en/actions/reference/limits)

- **Public repositories:** Standard GitHub-hosted runners are **free and unlimited**. Larger runners are billed even on public repositories (we use standard runners only).
- **Private repositories:** Account plans receive monthly included compute (`$12` Free, `$18` Pro/Team, `$300` Enterprise Cloud); usage rounds up to the nearest whole minute per job at these per-minute USD rates (GitHub replaced the older 1x/2x/10x multiplier table with direct per-minute SKUs):
  - Linux 1-core x64 (`actions_linux_slim`): `$0.002/min`
  - Linux 2-core x64 (`actions_linux`): `$0.006/min`
  - Linux 2-core arm64 (`actions_linux_arm`): `$0.005/min`
  - Windows 2-core x64/arm64 (`actions_windows` / `actions_windows_arm`): `$0.010/min`
  - macOS 3-core M1 or 4-core Intel (`actions_macos`): `$0.062/min`
  - Note: Legacy multiplier ratios were 1x Linux / 2x Windows / 10x macOS; current direct SKU ratio is ~1x / 1.67x / 10.3x.

## 3. Actions Limits

Sources:
- [Actions limits](https://docs.github.com/en/actions/reference/limits)
- [Workflow commands for GitHub Actions](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)
- [Changelog: workflow_dispatch 25 inputs](https://blog.github.com/changelog/2025-12-04-actions-workflow-dispatch-workflows-now-support-25-inputs/)
- [Configuring retention period](https://docs.github.com/en/organizations/managing-organization-settings/configuring-the-retention-period-for-github-actions-artifacts-and-logs-in-your-organization)

| Limit | Verified Value |
| --- | --- |
| Job matrix size | `256` jobs per workflow run |
| `workflow_dispatch` inputs | `25` inputs (increased from 10 on `2025-12-04`) |
| Workflow file size | `500 KB` per file |
| GitHub-hosted job timeout | `6 hours` (`15 min` for `ubuntu-slim`) |
| Concurrent jobs (GitHub Free) | `20` total; **max `5` concurrent macOS jobs** |
| Concurrent jobs (GitHub Pro) | `40` total; max `5` concurrent macOS jobs |
| Artifact storage (Free / Pro) | `500 MB` / `1 GB` (shared with Packages) |
| Default retention | `90 days` (public repos configurable `1–90` days; private `1–400` days; applies to artifacts, logs, and since Oct 2026 checks/runs/statuses) |
| Per-step command file (`GITHUB_STEP_SUMMARY`) | `1 MiB` |
| Workflow artifacts per job | `500` |
| `GITHUB_TOKEN` REST API rate limit | `1,000` requests/hour/repository |

## 4. GitHub Pages Deployment from Actions

Source: [Using custom workflows with GitHub Pages](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)

- Available on **public repositories** with GitHub Free and Free for organizations (private repos require Pro/Team/Enterprise).
- Official actions: `actions/configure-pages`, `actions/upload-pages-artifact` (gzip tar under 10 GB, no symlinks/hardlinks), `actions/deploy-pages`.
- Minimum deploy-job permissions: `contents: read`, `pages: write`, `id-token: write`.
- Uses deployment environment `github-pages` (supports required reviewers in repository settings; exact UI path may have changed).

## 5. Provenance REST API

Source: [REST API endpoints for workflow runs](https://docs.github.com/en/rest/actions/workflow-runs)

- `GET /repos/{owner}/{repo}/actions/runs/{run_id}` returns `head_sha`, `conclusion`, `path`, `event`, `run_attempt`, `repository`, and `head_repository` (allowing fork-origin checks).
- Fine-grained / `GITHUB_TOKEN` permission required: `actions: read` (unauthenticated read also works for public repositories).

## 6. Pinned Action Commit SHAs (Resolved `2026-12-23` via `gh api`)

| Action | Tag / Ref | Full Commit SHA |
| --- | --- | --- |
| `actions/checkout` | `v7.0.1` | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| `actions/setup-python` | `v7.1.0` | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` |
| `actions/upload-artifact` | `v7.0.2` | `cf430e030ddbb5b0abf93d22962f4752f3646cd9` |
| `actions/download-artifact` | `v8.0.2` | `9000827ccba6bdab643e8b6fd33ac0654aef8333` |
| `actions/setup-node` | `v7.2.0` | `8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce` |
| `actions/setup-java` | `v6.3.0` | `d1374f8ac74474200d16ef8ecee22c7ae7a51880` |
| `actions/setup-dotnet` | `v6.1.0` | `0f4a354dd5547a28c70b7853dbd95d5b67886e73` |
| `actions/setup-go` | `v7.1.0` | `d8cbb8045d7f43706b9177cceb36c1f91a6644d5` |
| `dtolnay/rust-toolchain` | `stable` | `e3de266d830a87de7ef0d2a8fd0427848d6e58f1` |
| `actions/configure-pages` | `v6.0.0` | `45bfe0192ca1faeb007ade9deae92b16b8254a0d` |
| `actions/upload-pages-artifact` | `v5.0.1` | `184611a949513b20f61dfa428290541c8711cfdf` |
| `actions/deploy-pages` | `v5.0.1` | `368f82528645a54fb793d4d04e342629a3f51346` |

## 7. Tool Provisioning & Linux Kernel Notes

- Source: [actions/runner-images](https://github.com/actions/runner-images)
- Do **not** assume exact preinstalled versions on runner images: `proof-matrix.yml` explicitly invokes `setup-python`, `setup-node`, `setup-java`, `setup-dotnet`, `setup-go`, or `dtolnay/rust-toolchain` for each cell's language, and the X0 provisioning canary records exact observed versions.
- Note on Linux `perf` / `py-spy`: GitHub-hosted Ubuntu runners restrict unprivileged `perf_event_paranoid` (reported upstream in [`actions/runner-images#11789`](https://github.com/actions/runner-images/issues/11789)). On the local Linux devbox, `/proc/sys/kernel/perf_event_paranoid` is `2`. Caliper never modifies kernel sysctls; any CI setup requiring `sudo sysctl` is documented explicitly and otherwise tested as `expected-unsupported`.
