# X0 First CI Run Record (`main` at `a12fe91` — **38/38 PASS**)

## Green Re-run on `main` (`a12fe910c1c4c9a7dadadba0e61cf658e90bf8d5`, `2026-12-23`)

| Workflow | Status | Passed / Total | Run URL |
| --- | --- | --- | --- |
| **Proof Matrix** (`areas=canary`) | **PASS** | **38 / 38** (12 Linux, 12 Windows, 11 macOS + plan/build/aggregate) | https://github.com/Jayfraggs/caliper/actions/runs/51290626110 |
| **Tests** | **PASS** | **10 / 10** (incl. `windows-latest / Python 3.12`) | https://github.com/Jayfraggs/caliper/actions/runs/51290607518 |
| **Lint and Static Checks** | **PASS** | **1 / 1** | https://github.com/Jayfraggs/caliper/actions/runs/51290607468 |
| **Docs Site** | **PASS** | **1 / 1** | https://github.com/Jayfraggs/caliper/actions/runs/51290607505 |

Both fixes from `proof/x1b` (`time.perf_counter()` in `CommandRunner`, plain `$RUNNER_TEMP` heredoc in `proof-matrix.yml`) worked on the first run.

---

## Initial Run History (`main` at `5d54f74`)

- **Date:** `2026-12-23`
- **Branch / SHA:** `main` (`5d54f7490c0b3582a69fbb3123efbca6592498c2`)
- **Proof Matrix (`areas=canary`, 38 jobs):** https://github.com/Jayfraggs/caliper/actions/runs/51272374901 (**26/38 PASS, 12/38 FAIL**)
  - **`plan` & `build`:** **PASS**
  - **All 12/12 Linux cells (`ubuntu-24.04`, `ubuntu-24.04-arm`, `ubuntu-latest`, Python 3.11–3.13, all 8 languages):** **PASS**
  - **All 12/12 Windows cells (`windows-2025`, `windows-11-arm`, `windows-latest`, Python 3.11–3.13, all 8 languages):** **PASS**
  - **All 11 macOS cells (`macos-15`, `macos-15-intel`):** **FAIL** — bash 3.2 syntax error (`unexpected EOF while looking for matching ''`) caused by single-quoted heredoc nested inside `$(...)` in `.github/workflows/proof-matrix.yml`. Fixed in `a12fe91` by writing `expected_ver.txt` and `test_paths.txt` to `$RUNNER_TEMP` using a plain heredoc.
  - **`Aggregate and verify completeness`:** **FAIL** as designed — caught all 11 missing macOS cells (`Missing planned cells (11)`).

## Companion `main` CI Runs (`5d54f74`)

| Workflow | Status | Run URL |
| --- | --- | --- |
| Docs Site | **PASS** (1/1) | https://github.com/Jayfraggs/caliper/actions/runs/51272360739 |
| Lint and Static Checks | **PASS** (1/1) | https://github.com/Jayfraggs/caliper/actions/runs/51272360720 |
| Action Smoke Test (G2) | **PASS** (1/1) | https://github.com/Jayfraggs/caliper/actions/runs/51272441239 |
| Self-Benchmark (G5) | **PASS** (2/2) | https://github.com/Jayfraggs/caliper/actions/runs/51272447094 |
| Tests | **9/10 PASS** (`windows-latest / Python 3.12` failed) | https://github.com/Jayfraggs/caliper/actions/runs/51272360723 |

### `windows-latest / Python 3.12` Failure Root Cause & Fix
- Both failing tests (`test_calibrate_benchmark_and_store_exclusion` and `test_cli_benchmark_ab_worktree_and_no_git`) raised `ValueError('... must be > 0, got 0.0')` because `src/caliper/execution/runner.py` measured subprocess wall time with `time.monotonic()` (~15.6 ms tick granularity on Windows).
- Fixed in `a12fe91` by switching `CommandRunner` timing to `time.perf_counter()` (sub-microsecond monotonic clock on Linux, macOS, and Windows).
