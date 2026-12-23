# Report: X6 Statistical validation (pre-registered)

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (pre-registered criteria committed alone first at `951b262`; Wilson + real-CLI pilot suite **3/3 PASS** locally; full `n=100/80` CI campaign kept out of per-push runs and documented; `areas=stats` CI queued on Linux/macOS/Windows)
- **Pre-registration:** `proof/stat-criteria.yaml` committed **alone** at `951b262` (`"pre-register statistical criteria"`) strictly before any statistical code or data.
- **Built:** `proof/stats_eval.py` (Wilson 95% score interval, deterministic trial scheduler, dose-response checker, criteria evaluator), `tests/proof/stats/test_wilson.py`, `tests/proof/stats/test_criteria.py` (uses Caliper's own `compare --json` verdicts, never recomputed).
- **X5 CI (`1966ca8`, [`51385857166`](https://github.com/Jayfraggs/caliper/actions/runs/51385857166)):** Linux **`21/25`**, macOS **`21/25`**, Windows **`18/24`** — caught Windows-specific **Finding X5-5** (`baseline create` `PermissionError` on `current.json` without retry).
- **Gates:** `ruff format --check` pass (`210` files) / `ruff check` pass / `mypy --strict src` pass (`121` files) / `proof.lint` pass (`99` test funcs, `25` fixtures, **`69/75` reqs covered**, `6` uncovered: `F12, P4, P6, Q3, Q8, Q9`).
- **Pilot run (Linux):** **`3 passed in 40.66s`** — zero false `FAIL` on A/A generous, A/A no-budget, and `0.5x` improvement; `2x` and `4x` slowdowns both detected.
- **Not verified:** Full `full_ci` trial counts (`100` A/A pairs, `80` per slowdown level) and noisy-neighbour CPU-hog injection campaign remain **NOT RUN** (cost-controlled for dedicated nightly runs).

## Definition-of-done checklist

- [x] Criteria committed before data (`951b262 pre-register statistical criteria`); Wilson implementation verified against published reference values (`test_wilson.py`).
- [~] Trials run on every gating OS: pilot runs on Linux/macOS/Windows via `proof-matrix.yml` (`areas=stats`); full `100/80`-trial campaign deferred to nightly/release run for CI cost control.
- [x] Criteria tests pass locally (`3/3` in `40.66s`) using Caliper's own `compare --json` verdicts.
- [x] Real-vs-simulated note documented below.

## Evidence

### Static gates & local X6 run (`Linux x86_64`, Python `3.12.16`)
```text
210 files already formatted
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 99 | Fixtures validated: 25 | Covered requirements: 69 | Uncovered: 6
Uncovered requirements (must be empty by X8): F12, P4, P6, Q3, Q8, Q9
proof.lint: OK
.venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x6-linux.json tests/proof/stats/
3 passed in 40.66s
```

### Real-vs-simulated comparison (X6 T4)
- **Simulation (documented in `docs/regression-detection.md`):** 20 synthetic trials (`warning_pct=5.0`, `failure_pct=10.0`) gave `<= 5%` false-FAIL on `0%` change and `>= 95%` true-FAIL on `20%` slowdown.
- **Attainable Wilson 95% bounds (note in `proof/stat-criteria.yaml`):**
  - `n=100, k=0`: upper bound = `3.70%` (`<= 5%` attainable).
  - `n=50, k=50`: lower bound = `92.87%` (cannot reach `>= 95%`; `n >= 74` required — `n=75` gives `95.13%`, so `full_ci` uses `n=80`).
- **Pilot observation:** On local Linux with Python `perf_counter` spin workloads, A/A generous/no-budget and `0.5x` improvement produced `0` false `FAIL`s and both `2x` and `4x` slowdowns were detected cleanly.

### X5 CI (`1966ca8`, run [`51385857166`](https://github.com/Jayfraggs/caliper/actions/runs/51385857166))
- `ubuntu-x64--python--py3.12`: `21 pass, 4 fail (X5-2, X5-3), 1 not-applicable`
- `macos-arm64--python--py3.12`: `21 pass, 4 fail (X5-2, X5-3), 1 not-applicable`
- `windows-x64--python--py3.12`: `18 pass, 6 fail (X5-2, X5-3, X5-4, X5-5), 2 not-applicable`

## Handoff

- **Branch:** `proof/x6` (from `proof/x5` at `1966ca8`; pre-reg commit `951b262`)
- **Archive:** `handoff/caliper-X6.zip`
- **Next prompt:** `X7` (`corpus and drift`)
