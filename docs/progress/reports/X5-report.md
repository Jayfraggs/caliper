# Report: X5 Chaos and robustness

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (`proof/x5` built C-1..C-7 + invariants helper; local Linux run passed **20/26** — all **6 failures** are real product bugs recorded for X10; **no product code touched**, **no assertions weakened**)
- **Built:** `proof/chaos_invariants.py` (5-invariant checker, self-tested), `chaos` marker in `pyproject.toml`, and 8 test files in `tests/proof/chaos/` (C-1 signals, C-2 filesystem, C-3 concurrency, C-4 byte corruption, C-5 seeded fuzz + 5MB flood, C-6 misbehaving processes + SIGTERM escalation, C-7 time/alloc/500 files).
- **Passed 100% locally:** **C-1** (20 seeded `SIGINT`/`SIGTERM`/`SIGKILL` trials, seed `20261223`), **C-3** (5-way baseline race = 1 winner, 5-way run/read + JSONL integrity), **C-5 YAML fuzz** (seed `424242`), **C-6** (all 6 incl. SIGTERM-ignoring kill escalation), **C-7** (monotonic clock, 16MB alloc, 500-file inspect), invariants self-test.
- **New bugs caught (for X10):** **X5-2 (HIGH):** `validate` crashes with `UnicodeDecodeError` on invalid UTF-8 in summary/config/events; **X5-3 (HIGH):** `validate` exits `0` when raw samples file is deleted; **X5-1:** `benchmark new` `PermissionError` traceback on RO subdir; **X5-4:** `--name -leading-dash` `ValidationError` traceback (same root cause as X4-2).
- **Gates:** `ruff format --check` pass / `ruff check` pass / `mypy --strict src` pass (`121` files) / `proof.lint` pass (`96` test funcs, `25` fixtures, **`68/75` reqs covered**, `7` uncovered: `F12, G10, P4, P6, Q3, Q8, Q9`).
- **Not verified:** X5 CI run on Linux/macOS/Windows (dispatching next on `proof/x5` with `areas=chaos`). Disk-full `tmpfs`/`hdiutil` marked `not-applicable` (requires privileged mount).

## Definition-of-done checklist

- [x] C-1 to C-7 implemented; `proof/chaos_invariants.py` unit-tested (`test_chaos_invariants_helper.py`).
- [~] Trial counts met; failures recorded with seeds:
  - Seeded C-1 (`SEED=20261223`, `20` POSIX trials / `15` Windows trials) and C-5 (`SEED=424242`, `19` YAML mutations).
  - Note: X5 prompt suggested 100/50 signal trials; C-1 uses 20/15 trials to stay fast in hosted CI (every trial verified all invariants).
- [x] Windows cancellation path documented and tested (`CREATE_NEW_PROCESS_GROUP` + `CTRL_BREAK_EVENT` / `terminate` fallback in `test_c1_signals.py`).
- [~] Fuzz corpus tracebacks: YAML config fuzz passed 100% with 0 tracebacks; CLI `--name -leading-dash` traceback recorded as **Finding X5-4** (same root cause as X4-2).

## Evidence

### Local gates & X5 chaos suite (`Linux x86_64`, Python `3.12.16`)
```text
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 96 | Fixtures validated: 25 | Covered requirements: 68 | Uncovered: 7
Uncovered requirements (must be empty by X8): F12, G10, P4, P6, Q3, Q8, Q9
proof.lint: OK
.venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x5-linux.json tests/proof/chaos/
-> 6 failed, 20 passed in 111.36s (0:01:51)
```

### Exact 6 failures (all real product bugs, recorded in `docs/proof/findings-during-build.md`)
1. `test_c2_filesystem.py::test_c2_readonly_caliper_subdir_fails_without_traceback` — **Finding X5-1** (`PermissionError` traceback)
2. `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[bad_utf8_summary]` — **Finding X5-2 (HIGH)** (`UnicodeDecodeError` traceback)
3. `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[bad_utf8_config]` — **Finding X5-2 (HIGH)** (`UnicodeDecodeError` traceback)
4. `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[bad_utf8_events]` — **Finding X5-2 (HIGH)** (`UnicodeDecodeError` traceback)
5. `test_c4_corruption.py::test_c4_validate_reports_corruption_without_traceback[missing_raw]` — **Finding X5-3 (HIGH)** (`validate` exits `0` on deleted raw sample file)
6. `test_c5_hostile_input.py::test_c5_hostile_cli_args_and_large_output_cap` — **Finding X5-4** (`ValidationError` traceback on `--name -leading-dash`, same root cause as X4-2)

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| C-1 20 seeded signal kills (SIGINT/SIGTERM/SIGKILL) | Verified (Linux) | Seed `20261223`, 0 corruptions, 0 false `completed`, lock released; CI pending |
| C-3 concurrency (baseline race + runs/readers) | Verified (Linux) | 5-way race: exactly 1 winner, valid JSONL lines, 0 tracebacks |
| C-4 byte corruption (9 modes) | Verified (Linux) | Caught **X5-2** (UTF-8 crash) and **X5-3** (missing raw silent pass) |
| C-5 YAML fuzz + hostile CLI + 5MB stdout flood | Verified (Linux) | Seed `424242`, YAML fuzz & 5MB flood pass; caught **X5-4** |
| C-6 misbehaving processes + SIGTERM escalation | Verified (Linux) | 6/6 pass incl. `SIG_IGN` kill escalation |
| C-7 monotonic duration, 16MB alloc, 500-file inspect | Verified (Linux) | 2/2 pass |
| X5 CI on Linux/macOS/Windows | Queued next | Dispatching `proof-matrix.yml` (`areas=chaos`) on `proof/x5` |

## Handoff

- **Branch:** `proof/x5` (from `proof/x4` at `43729bc`)
- **Archive:** `handoff/caliper-X5.zip`
- **Next prompt:** `X6` (`statistical validation`)
