# Report: X1a Fixtures and oracles (Python, JavaScript, TypeScript, Go, Rust)

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (all 5 fixtures + 14 manifests + Linux calibration + 30/30 oracle self-tests green locally; Windows/macOS CI calibration & self-tests NOT RUN because `proof-matrix.yml` is not yet on `main`)
- **Built:** `caliper.proof.fixture/1` contract + schema + lint, 5 runnable fixtures (7 modes each), 5 detection-only fixtures (S1 canaries + nested traps), 4 native-framework fixture dirs (6 adapters), `proof/calibrate.py` + `proof/data/x1a-calibration-linux.json` + `proof/oracles.yaml`, and 30 oracle self-tests.
- **Gates:** `ruff` pass (`174 files`) / `mypy --strict src` pass (`121 files`) / `proof.lint` pass (`9` test funcs, `14` fixtures validated, `14` reqs covered, `61` uncovered) / oracle self-tests **`30 passed in 13.88s`** / `pytest -m proof --collect-only` `33/272` (`239` deselected).
- **Not verified:** Windows and macOS fixture builds, calibration, and oracle self-tests (CI only per D-50); `rust-native` Criterion compile/run (avoids crates.io fetch in X1a); `benchmarkjs_spin.cjs` (optional npm package `benchmark` not installed).
- **Needs you:** To unblock GitHub CI (`HTTP 404` on `workflow_dispatch`), place `.github/workflows/proof-matrix.yml` on `main` (or authorize pushing it / adding a temporary `push:` trigger), then dispatch `proof-matrix.yml` and proceed to `X1b`.

## Definition-of-done checklist

- [x] Fixture contract, schema and lint (`proof/schema/fixture.schema.json`, `proof/fixtures.py`, `proof/lint.py` validates `14` fixture manifests).
- [x] Five language fixtures with all modes (`spin`, `fail`, `crash`, `hang`, `alloc`, `hot`, `counter`), detection variants, canaries, traps (`python`, `javascript`, `typescript`, `go`, `rust`).
- [x] Native-framework fixtures only where adapters exist (`pytest-benchmark`, `pyperf`, `node-protocol`, `benchmarkjs`, `go-test-bench`, `criterion`); all 6 adapters exist in Caliper.
- [x] `proof/oracles.yaml` derived from measured 30-run Linux data with raw data committed (`proof/data/x1a-calibration-linux.json`).
- [ ] Oracle self-tests pass on every cell in CI — **30/30 passed locally on Linux**; Windows/macOS **NOT RUN** (CI-only per D-50; `proof-matrix.yml` returned `HTTP 404` because it is not yet on `main`).

## Evidence

### Push & dispatch attempt for `proof/x0`
```text
To https://github.com/Jayfraggs/caliper.git
 * [new branch]      proof/x0 -> proof/x0
branch 'proof/x0' set up to track 'origin/proof/x0'.
HTTP 404: workflow proof-matrix.yml not found on the default branch (https://api.github.com/repos/Jayfraggs/caliper/actions/workflows/proof-matrix.yml)
```

### X1a Linux startup calibration (30 runs each, no Caliper involved)
```text
Calibrating go-basic (30 runs)...
Calibrating javascript-basic (30 runs)...
Calibrating python-basic (30 runs)...
Calibrating rust-basic (30 runs)...
Calibrating typescript-basic (30 runs)...
Wrote proof/data/x1a-calibration-linux.json and proof/oracles.yaml
```
Derived Linux oracles:
- `go`: median `2.494 ms`, p95 `4.716 ms`, p99 `6.188 ms` → `spin_ms_fast=100`, `spin_ms_slow=300`, fast upper `131.188 ms`
- `rust`: median `3.312 ms`, p95 `5.08 ms`, p99 `5.79 ms` → `spin_ms_fast=100`, `spin_ms_slow=300`, fast upper `130.79 ms`
- `python`: median `66.2 ms`, p95 `76.159 ms`, p99 `78.566 ms` → `spin_ms_fast=762`, `spin_ms_slow=2286`, fast upper `1031.066 ms`
- `javascript`: median `71.129 ms`, p95 `100.253 ms`, p99 `120.431 ms` → `spin_ms_fast=1003`, `spin_ms_slow=3009`, fast upper `1374.181 ms`
- `typescript`: median `139.757 ms`, p95 `154.785 ms`, p99 `168.128 ms` → `spin_ms_fast=1548`, `spin_ms_slow=4644`, fast upper `2103.128 ms`

### X1a oracle self-tests (no Caliper involved)
```text
$ .venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x1a-oracles.json ... tests/proof/platform/test_x1a_fixture_oracles.py
collected 30 items
..............................                                           [100%]
============================= 30 passed in 13.88s ==============================
```

### Native fixture syntax/smoke checks (no Caliper involved)
```text
{"caliper_protocol":1,"metric":"wall_time_ms","unit":"ms","samples":[5.071450999999996,5.143553000000011,8.562700000000007,5.009276999999997,5.011337999999995],"sink":157995134}
NATIVE FIXTURES OK
```

### Static gates, lint, docs, identity, collect-only
```text
174 files already formatted
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 9 | Fixtures validated: 14 | Covered requirements: 14 | Uncovered: 61
proof.lint: OK
PASS  required root files exist
PASS  all relative links and anchors in root and docs resolve
PASS  README references assets/caliper.jpeg
PASS  no local absolute paths in root and docs
4/4 checks passed. Markdown files checked: 152.
Identity check passed (0 forbidden hits, 1 warning(s)).
33/272 tests collected (239 deselected) in 0.90s
```

## Claims table

| Claim | Label (Verified / Partially verified / Documented / NOT RUN) | What was and was not tested |
|---|---|---|
| 5 runnable fixtures (`python`, `javascript`, `typescript`, `go`, `rust`) implement all 7 modes | Verified (Linux) | `30/30` oracle self-tests passed on Linux; Windows/macOS NOT RUN |
| 5 detection-only fixtures carry S1 canaries and nested traps | Partially verified | Schema-validated by `proof.lint`; actual Caliper inspection runs in X2 (X1a forbids running Caliper) |
| Native-framework fixtures created only for existing adapters | Verified | Verified against `caliper benchmark adapters --json` / `integrations --json`; `node-protocol`, `go-native`, and Python syntax checked; `rust-native` Criterion & `benchmarkjs_spin.cjs` not executed offline |
| `proof/oracles.yaml` derived from real 30-run startup measurements | Verified (Linux) | `proof/data/x1a-calibration-linux.json` committed; Windows/macOS marked `measured: false` |
| `proof-matrix.yml` dispatched on GitHub | NOT RUN | `HTTP 404`: workflow must exist on default branch `main` before `workflow_dispatch` |

## Platforms and tool versions actually exercised

- **Linux devbox (`x86_64`):** Python `3.12.16`, Node `v22.23.5` (native TypeScript type-stripping), Go `1.24.3`, Cargo `1.100.0`.
- **Windows / macOS / ARM64:** **NOT RUN** (CI only per D-50).

## Deviations and new decisions

- TypeScript fixture runs directly via **Node 22 native type-stripping** (`node src/proofbin.ts`), recorded in `fixtures/proof/typescript/fixture.yaml`, avoiding offline `npm install tsc`/`tsx` dependencies.
- Go and Rust `hang` modes re-exec themselves with `CALIPER_PROOF_MODE=sleep-child` instead of calling external `sleep`, ensuring cross-platform Windows support.
- `proof/oracles.yaml` marks `windows` and `macos` explicitly `measured: false` rather than guessing startup overhead.
- Oracle self-test `test_fixture_alloc_raises_peak_rss` is scoped to Linux/macOS (`resource.getrusage`); Windows returns `not-applicable` cleanly via `mark_not_applicable`.

## Known gaps and risks

1. **`proof-matrix.yml` cannot be dispatched via `gh workflow run` until it is on `main`.** X0 CI canary and X1a CI calibration/self-tests are both blocked on that single GitHub requirement.
2. **TypeScript startup overhead (`139.8 ms` median, `154.8 ms` p95) yields `spin_ms_fast=1548 ms`**, which will make X2/X6 TypeScript timing runs slower than Go/Rust (`100 ms`). Worth confirming whether compiled JS or Node 22 `--strip-types` is preferred for X6 trials.
3. **`rust-native` (`criterion`) and `benchmarkjs_spin.cjs` (`benchmark` npm pkg)** are written but not compiled/executed offline here.
4. **61 of 75 requirements remain uncovered** (expected until X2–X8).

## Handoff

- **Branch:** `proof/x1a` (branched from pushed `proof/x0` at `96ec6df`).
- **Commits:** `606c9de`, `d6410da`, `273dd4d`, plus final X1a calibration/oracles/tests/report commit.
- **Archive:** `handoff/caliper-X1a.zip`.
- **Next prompt:** `X1b` (Java, C#, C/C++ fixtures and oracles) — or first land `.github/workflows/proof-matrix.yml` on `main` to run X0/X1a on GitHub Actions.
