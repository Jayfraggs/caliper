# Report: X1b Fixtures and oracles (Java, C#, C/C++), monorepo and edge fixtures

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (all 8 languages built, calibrated on Linux, and **49/49** oracle self-tests passing locally; `main` CI ran — 26/38 `Proof Matrix` passed incl. ALL Linux+Windows ARM/x64 cells, and both CI bugs are fixed on `proof/x1b` pending merge/re-run)
- **Built:** Java, C#, C/C++ (Release + Debug variant) runnable fixtures, 3 detection fixtures, 3 native-framework fixtures (`jmh`, `benchmarkdotnet`, `google-benchmark`), 8-ecosystem `monorepo` + static/dynamic traps, `unsupported` & `empty` fixtures, hand-written golden JSONs (`proof/golden/`), 8-language Linux `proof/oracles.yaml`, and 19 X1b oracle self-tests.
- **CI Fixes (on `proof/x1b`):** `CommandRunner` switched from `time.monotonic()` to `time.perf_counter()` (fixes `0.0 ms` on Windows 3.12); `proof-matrix.yml` heredoc un-nested from `$(...)` (fixes all 11 macOS bash 3.2 cells).
- **Gates:** `ruff` pass (`176` files) / `mypy --strict src` pass (`121` files) / `proof.lint` pass (`16` test funcs, `25` fixtures validated, `14` reqs covered, `61` uncovered) / X1b oracle self-tests **`19 passed in 50.15s`**.
- **Needs you:** Merge/push `proof/x1b` to `main` and re-dispatch `proof-matrix.yml` (`areas=canary`) to verify macOS 11/11 and Windows 3.12 10/10, then move to **X2**.

## Definition-of-done checklist

- [x] Eight languages with fixtures, modes (`spin`, `fail`, `crash`, `hang`, `alloc`, `hot`, `counter`), and passing oracle self-tests locally on Linux (`30/30` X1a + `19/19` X1b = `49/49`).
- [x] Native-framework fixtures for implemented adapters (`jmh`, `benchmarkdotnet`, `google-benchmark` added; X1a added `pytest-benchmark`, `pyperf`, `node-protocol`, `benchmarkjs`, `go-test-bench`, `criterion`).
- [x] Monorepo (all 8 ecosystems + workspaces + static traps + `proof/edge_fixtures.py` dynamic traps), `unsupported`, and `empty` fixtures with hand-written golden JSONs (`proof/golden/`).
- [x] `proof/oracles.yaml` complete for all 8 languages on Linux with raw data (`proof/data/x1a-calibration-linux.json`, `proof/data/x1b-calibration-linux.json`).
- [ ] CI calibration and self-tests on Windows/macOS — Linux & Windows **canary** passed (`24/24` in `51272374901`); macOS canary fix + Windows `perf_counter` fix are ready on `proof/x1b` pending re-run.

## Evidence

### `main` (`5d54f74`) GitHub Actions Runs
- `Docs Site`: **PASS** (`51272360739`)
- `Lint and Static Checks`: **PASS** (`51272360720`)
- `Action Smoke Test (G2)`: **PASS** (`51272441239`)
- `Self-Benchmark (G5)`: **PASS** (`51272447094`)
- `Tests`: `9/10` PASS (`51272360723`) — `windows-latest / Python 3.12` failed with `ValueError: ... must be > 0, got 0.0` (fixed via `time.perf_counter()` in `src/caliper/execution/runner.py`).
- `Proof Matrix (areas=canary)`: `26/38` PASS (`51272374901`) — ALL 12/12 Linux & ALL 12/12 Windows cells passed (incl. ARM64 & latest); all 11 macOS cells failed on bash 3.2 heredoc quoting inside `$(...)` (fixed via plain heredoc writing to `$RUNNER_TEMP`); `aggregate` correctly caught all 11 missing cells.

### X1b Linux startup calibration (30 runs each, no Caliper)
- `cpp`: median `3.827 ms`, p95 `4.884 ms`, p99 `5.277 ms` → `spin_ms_fast=100`, `spin_ms_slow=300`
- `csharp`: median `59.966 ms`, p95 `68.427 ms`, p99 `69.909 ms` → `spin_ms_fast=685`, `spin_ms_slow=2055`
- `java`: median `70.793 ms`, p95 `85.599 ms`, p99 `87.937 ms` → `spin_ms_fast=856`, `spin_ms_slow=2568`

### X1b oracle self-tests (no Caliper)
```text
$ .venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x1b-oracles.json ... tests/proof/platform/test_x1b_fixture_oracles.py
collected 19 items
...................                                                      [100%]
============================= 19 passed in 50.15s ==============================
```

### Static gates & lint
```text
176 files already formatted
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 16 | Fixtures validated: 25 | Covered requirements: 14 | Uncovered: 61
proof.lint: OK
4/4 checks passed. Markdown files checked: 153.
Identity check passed (0 forbidden hits, 1 warning(s)).
```

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| Java, C#, C/C++ (Release + Debug) runnable fixtures implement all 7 modes | Verified (Linux) | `19/19` oracle self-tests passed on Linux; Windows/macOS NOT RUN for X1b oracles |
| Native fixtures (`jmh`, `benchmarkdotnet`, `google-benchmark`) | Documented | Manifests schema-validated; not built offline in X1b (require Maven/NuGet/CMake deps) |
| Monorepo, `unsupported`, `empty` + hand-written golden JSONs | Partially verified | Written by hand from layout without running Caliper; actual `inspect` runs in X2 |
| `main` Proof Matrix canary (`ubuntu-24.04`, `ubuntu-24.04-arm`, `windows-2025`, `windows-11-arm`) | Verified (CI) | `24/24` Linux+Windows cells passed in run `51272374901` |
| macOS Proof Matrix canary | Partially verified | Fixed bash 3.2 heredoc bug on `proof/x1b`; needs CI re-run |
| Windows `perf_counter` fix in `CommandRunner` | Partially verified | Fixes root cause of `0.0 ms` in `51272360723`; needs Windows CI re-run |

## Known gaps and risks

1. **`proof/x1b` fixes (`runner.py`, `proof-matrix.yml`) are local on `proof/x1b`** until merged/pushed to `main` and re-dispatched.
2. **Windows/macOS calibration entries in `proof/oracles.yaml`** remain `measured: false` (CI-only per D-50).
3. **Native fixtures (`java-native`, `csharp-native`, `cpp-native`, `rust-native`)** are not yet compiled/run in CI (deferred to X2/X7 where CI caches/network budget apply).
4. **Symlink traps** are materialized dynamically by `proof/edge_fixtures.py` so Windows Git checkouts without Developer Mode never fail.

## Handoff

- **Branch:** `proof/x1b` (branched from `main` at `5d54f74`).
- **Commits:** `8344950`, `d89e5e1`, `e4e3561`, plus final X1b calibration/tests/fixes/report commit.
- **Archive:** `handoff/caliper-X1b.zip`.
- **Next prompt:** **X2** (`language scenario matrix`), after merging `proof/x1b` to `main` and re-running `Tests` + `Proof Matrix` (`areas=canary`).
