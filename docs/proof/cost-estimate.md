# Proof Matrix Cost Estimate

> **Status:** **ESTIMATE** (no full GitHub Actions run of `proof-matrix.yml` has occurred yet).  
> **Repository visibility:** `Jayfraggs/caliper` is **`PUBLIC`** (`2026-12-23`), so standard GitHub-hosted runners are **free and unlimited** for this repository.

The private-repository dollar table below is provided in case the repo is ever made private or forked privately. Rates are from [GitHub Actions runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing) verified `2026-12-23` (GitHub rounds each job up to the nearest whole minute):

- Linux x64 (`actions_linux`): **`$0.006/min`** (legacy ratio: `1x`)
- Linux arm64 (`actions_linux_arm`): **`$0.005/min`**
- Windows x64/arm64 (`actions_windows` / `actions_windows_arm`): **`$0.010/min`** (legacy ratio: `2x`)
- macOS M1/Intel (`actions_macos`): **`$0.062/min`** (legacy ratio: `10x`)

## Per-Run Job Counts (`proof/matrix.yaml`)

- Overhead jobs: `plan` (1 Linux, ~1 min) + `build` (1 Linux, ~1 min) + `aggregate` (1 Linux, ~1 min) = **3 jobs**.
- Gating matrix cells: `3` OSes × `8` languages + `3` OSes × `2` extra Python versions = **30 cells** (`10` Linux, `10` Windows, `10` macOS).
- Canary cells (non-gating): **5 cells** (`2` Linux, `2` Windows, `1` macOS Intel).
- **Total per run with canaries:** **38 jobs** (well below GitHub's `256` matrix job limit).

## Estimated Cost per Run (**ESTIMATE**)

| Scope | Runner | Jobs | Est. Min / Job (canary) | Est. Min / Job (full suite) | Private USD (1× canary) | Private USD (1× full) | Private USD (3× full, D-56) | Public Repo |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Overhead (`plan`, `build`, `aggregate`) | Linux x64 | 3 | 1 | 1 | `$0.018` | `$0.018` | `$0.054` | **`$0.00`** |
| Gating Linux | `ubuntu-24.04` | 10 | 2 | 6 | `$0.120` | `$0.360` | `$1.080` | **`$0.00`** |
| Gating Windows | `windows-2025` | 10 | 3 | 8 | `$0.300` | `$0.800` | `$2.400` | **`$0.00`** |
| Gating macOS | `macos-15` | 10 | 3 | 7 | `$1.860` | `$4.340` | `$13.020` | **`$0.00`** |
| Canary runners | mixed (2L/2W/1M) | 5 | 2–3 | 2–3 | `$0.268` | `$0.268` | `$0.804` | **`$0.00`** |
| **Total** | | **38** | | | **`$2.566`** | **`$5.786`** | **`$17.358`** | **`$0.00`** |

## Operational Notes & Assumptions

- **Wall-clock bottleneck:** GitHub Free limits accounts to **5 concurrent macOS jobs** (`20` total concurrent). With `10` gating macOS jobs (`11` with `macos-15-intel`), expect 2–3 macOS waves (~15–25 minutes wall time for a full run).
- **No `*-latest` gating:** Only pinned labels (`ubuntu-24.04`, `windows-2025`, `macos-15`) gate publication.
- **No PR triggers:** `proof-matrix.yml` runs only via `workflow_dispatch` and weekly schedule.
- Update this estimate with **measured** job durations after the first real `areas=canary` CI run.
