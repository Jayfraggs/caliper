# X11 Report — AFTER Run 1 & Mechanical Comparison

- **Verdict:** **PARTIAL (PASS on `red->green` flips & zero product regressions; `K=3` green runs, `showcase`, and Windows `PermissionError` remain open)**
- **Branch:** `proof/x11` (from `proof/x10` at `7101b01`)
- **Product `A`:** `7101b01` | **Frozen Suite `S`:** `609559b` (`suite_sha_identical: true`)
- **BEFORE run:** [`51432478884`](https://github.com/Jayfraggs/caliper/actions/runs/51432478884) (`1,291` records)
- **AFTER run 1:** [`51446298375`](https://github.com/Jayfraggs/caliper/actions/runs/51446298375) (`1,306` records, manifest SHA-256 verified, committed unmodified at `docs/proof/data/after/7101b01-609559b/run-1/`)

## Mechanical Diff (`docs/proof/data/after/7101b01-609559b/comparison.json`)

- **`red->green`:** **`60` cells across `23` tests**
  - `scenario`: **24/24** `test_step03_define_validate_and_reject_invalid[*]` (all 8 langs × all 3 OSes — `X2-1` eliminated!)
  - `chaos`: `13` cells (`bad_utf8_*` 9/9, `missing_raw` 3/3, `c5_hostile_cli_args` 1/1, `c3_concurrent_baseline` 1/2)
  - `conformance`: `11` cells (`X3-1` 3/3, `X3-4` 3/3, `X3-5` 2/3, `X3-6` 2/3, `X3-7` 1/1)
  - `platform`: `10` cells (`X3-7` awkward paths 3/3, `X4-1` read-only parent 6/6, `typescript` spin oracle 1/1)
  - `stats`: `1` cell (`test_real_runner_statistical_validation_pilot` passed on 1 previously noisy runner)
- **`green->red`:** **`1` cell** — `test_fixture_spin_within_oracle_tolerance[javascript]` on `ubuntu-x64--python--py3.12` (`ENV_INFRA` runner CPU noise on un-scoped JS oracle test). **Zero product regressions.**
- **`red->red` (83 cells):**
  - 3 Windows-only `PermissionError` cells (`windows-x64--python--py3.12`): `test_c3_concurrent_baseline_create_and_jsonl_integrity` (`current.json.tmp.*`), `test_exit_codes_4_7_8_9`, and `test_safety_rules_3_4_12_timeout_and_run_lock`.
  - Pre-existing `SPEC_GAP` (`X3-2` 21 cells, `X3-3` 3 cells), `TEST_BUG` (S-A/S-I plain-Click `--help` 8 cells), `ENV_INFRA` (un-scoped oracle self-tests & WSL stub), and intentional `X4-2` ASCII slug rejection (9 cells, clean exit `2` with no traceback).

## Remaining for Full X11 Exit Criteria

1. Fix the single Windows `PermissionError` (`msvcrt.locking` / live `current.json.tmp.*` unlink) if a clean Windows run is desired.
2. Decide on `X3-2`/`X3-3` spec gaps and re-freeze suite with plain-Click `--help` + language-scoped oracle self-tests (D-52).
3. Run `after-2` and `after-3` plus the dedicated `showcase` area (D-66) for `K = 3` consecutive green runs.
