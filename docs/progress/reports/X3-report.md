# Report: X3 Conformance suites (S-A through S-J)

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (all 10 suites built & run on Linux: **47/59 passed**, **12/59 failed** — every single failure is a verified product bug logged in `docs/proof/findings-during-build.md` for X10; **no product code touched**, **no assertions weakened**)
- **Built:** `tests/proof/conformance/test_{sa..sj}_*.py` (10 suites, 33 test funcs / 59 collected cases), archived historical configs `fixtures/proof/configs/v1_{0..6}.yaml`, and Windows C++ fixture fix `NOMINMAX` (`fixtures/proof/cpp/main.cpp`, resolves X2 CI `windows-x64--cpp--py3.12`).
- **X2 CI (`5ac6381`, run [`51310929385`](https://github.com/Jayfraggs/caliper/actions/runs/51310929385)):** **23/24 cells** (`8/8` Linux, `8/8` macOS, `7/8` Windows) hit only Finding X2-1; Windows C++ hit MSVC `NOMINMAX` (fixed on `proof/x3`).
- **Gates:** `ruff format --check` pass / `ruff check` pass / `mypy --strict src` pass / `proof.lint` pass (`63` test funcs, `25` fixtures, **`68/75` reqs covered**, `7` uncovered: `F12, G10, P4, P6, Q3, Q8, Q9`).
- **Key bugs caught (for X10):** **X3-5 (HIGH):** `FileLock` unlinks an actively locked POSIX file if a dead PID remains; **X3-6:** `profile --tool <unknown> -- <cmd>` crashes exit `1` vs `8`; **X3-4:** `history events` crashes on truncated JSONL tail; **X3-2:** `validate` doesn't migrate `1.0`–`1.6` configs; **X3-1:** `analysis.minimum_samples=1` accepted; **X3-3:** `BenchmarkRun` rejects unknown extension fields.
- **Not verified:** X3 CI across Linux/macOS/Windows (dispatching next on `proof/x3`, keeping `main` untouched) and X2 20× flake run (dedicated workflow input would require modifying `main`).
- **Needs you:** Review X3 CI results once finished, then proceed to **X4** (`platform, install, portability`).

## Definition-of-done checklist

- [x] Suites A to J implemented with independent expected values (black-box argv-only via `proof/cli_runner.py`, zero `caliper.*` imports per D-51; R-7 quantiles computed independently via stdlib Hyndman & Fan Type 7).
- [x] Every documented command, option, config key, exit code, schema name, record type, status, flag, verdict and policy has at least one passing test, or a failing test recorded in `docs/proof/findings-during-build.md` (`47` passed, `12` failed mapping 1-to-1 to Findings X3-1..X3-6).
- [x] 12 safety rules and non-interactive approval gate covered, with enforced-vs-advisory stated plainly in `test_sf_safety_rules.py`.
- [x] Privacy (marker ASCII+non-ASCII home dir + secret env var leak scan) and offline no-network execution proven locally; README quick start executed verbatim locally.
- [ ] CI run on all three OSs for X3 + X2 Windows C++ fix — dispatching immediately after committing `proof/x3` (without touching `main`).

## Evidence

### Local gates & full X3 conformance run (`Linux x86_64`, Python `3.12.16`)
```text
.venv/bin/ruff format --check .       -> PASS
.venv/bin/ruff check .                -> PASS
.venv/bin/mypy --strict src           -> PASS
.venv/bin/python -m proof.lint        -> Proof tests checked: 63 | Fixtures validated: 25 | Covered requirements: 68 | Uncovered: 7
                                         Uncovered requirements (must be empty by X8): F12, G10, P4, P6, Q3, Q8, Q9
                                         proof.lint: OK
.venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x3-linux.json tests/proof/conformance/
-> 12 failed, 47 passed in 192.79s (0:03:12)
```

### Exact 12 failures (all real product bugs, recorded in `docs/proof/findings-during-build.md`)
1. `test_sb_exit_codes.py::test_exit_codes_4_7_8_9` — **Finding X3-6** (`profile --tool nonexistent -- <cmd>` crashes exit `1` vs `8`)
2. `test_sc_configuration.py::test_invalid_config_values_rejected_exit_2[analysis-minimum_samples-1]` — **Finding X3-1** (`1` accepted with exit `0`, docs specify `>= 2`)
3. `test_sc_configuration.py::test_historical_config_schema_migration_with_backup[1.0..1.6]` (`7` cases) — **Finding X3-2** (`validate` rejects old schemas with exit `2`, no migration backup)
4. `test_sd_records_storage.py::test_record_tolerates_unknown_extension_field` — **Finding X3-3** (`BenchmarkRun` uses `extra="forbid"`)
5. `test_sd_records_storage.py::test_corrupt_record_and_truncated_jsonl_detected` — **Finding X3-4** (`history events --json` unhandled `JSONDecodeError` traceback on truncated tail)
6. `test_sf_safety_rules.py::test_safety_rules_3_4_12_timeout_and_run_lock` — **Finding X3-5 (HIGH)** (`FileLock.acquire()` unlinks actively locked POSIX file if stale dead PID remains)

### Suites passing 100% locally
- **S-A (`test_sa_cli_surface.py`):** 4/4 PASS (top-level CLI matches `docs/cli-reference.md`, all `--help` exit `0`, unknown opt exit `2`, `--version`, JSON `schema` envelopes)
- **S-E (`test_se_verdicts_stats.py`):** 5/5 PASS (all 5 verdicts × 3 policies exit-code matrix, D-19 no-budget cap, `higher_is_better`, environment `different` → `INCONCLUSIVE`, independent R-7 check, withholding thresholds, `G11` profile rejection, budget validation)
- **S-G (`test_sg_privacy_offline.py`):** 2/2 PASS (ASCII + non-ASCII marker home + secret env never leaked; socket guard verifies 0 network attempts)
- **S-H (`test_sh_docs_executed.py`):** 4/4 PASS (audit docs `F1`, README quick start executed verbatim, docs exit codes/schemas, monorepo golden `F9`)
- **S-I (`test_si_skill_package.py`):** 3/3 PASS (`validate_package.py`, workflow quoted CLI commands exist, manual fallback text, pre-release PEP 440 ordering, `LOG.md` honesty)
- **S-J (`test_sj_packaging.py`):** 1/1 PASS (wheel & sdist contents, `LICENSE`, `py.typed`, bundled skill, proof exclusions, metadata, entry point)

## Claims table

| Claim | Label (Verified / Partially verified / Documented / NOT RUN) | What was and was not tested |
|---|---|---|
| X2 CI across 24 cells (`51310929385`) | Verified | 23/24 cells hit only Finding X2-1; Windows C++ hit MSVC `NOMINMAX` |
| X3 Suites S-A..S-J implemented & run on Linux | Verified | 47/59 pass, 12/59 fail (all 6 distinct genuine bugs documented for X10) |
| X3 static gates & `proof.lint` | Verified | `ruff`, `mypy --strict src`, `proof.lint` pass (`68/75` covered) |
| X3 CI on Windows/macOS/Linux + X2 C++ `NOMINMAX` fix | NOT RUN (queued next) | Triggering `proof-matrix.yml` (`areas=scenario,conformance`) on `proof/x3` after commit/push |
| X2 20× CI flake run | NOT RUN | Adding a dedicated `workflow_dispatch` input requires modifying `main`, kept untouched |

## Platforms and tool versions actually exercised

- **Local Linux:** `x86_64`, Python `3.12.16`, installed `.venv/bin/caliper` (`2.0.0rc1`).
- **GitHub Actions (X2 `51310929385`):** `ubuntu-24.04` (x64), `macos-15` (arm64), `windows-2025` (x64), Python `3.12`.

## Deviations and new decisions (also in `docs/decisions.md`)

- **No product fixes in X3:** Findings X3-1 through X3-6 are kept failing honestly for X10.
- **Note X3-N1:** `docs/schemas.md` documents `change_percent` while `caliper compare --json` emits `worsening_pct` (and `interval.point_pct`); S-E determinism test checks `worsening_pct`.
- **Fixture fix X2-F1:** Added `#define NOMINMAX` before `#include <windows.h>` in `fixtures/proof/cpp/main.cpp` (fixture bug only, not product code).

## Known gaps and risks (most serious first; label suspicions as suspicions)

1. **Finding X3-5 (HIGH):** POSIX `FileLock` stale-PID unlink TOCTOU race allows concurrent benchmark runs when a dead PID lingers in `run.lock`.
2. **Finding X3-6:** `profile --tool <nonexistent> -- <cmd>` crashes exit `1` instead of exit `8`.
3. **Finding X3-4:** `history events --json` crashes with unhandled `JSONDecodeError` on truncated tail line.
4. **Finding X3-2:** `validate` does not auto-migrate historical `1.0`–`1.6` configs with backup.
5. **Finding X3-1:** `analysis.minimum_samples: 1` accepted (docs say `>= 2`).
6. **Finding X3-3:** `BenchmarkRun` forbids unknown extension fields (`extra="forbid"`).
7. **20× CI flake run NOT RUN:** Requires modifying `main` workflow inputs (explicitly avoided).

## Handoff

- **Branch:** `proof/x3` (branched from `proof/x2` at `5ac6381`; `main` untouched at `a12fe91`)
- **Archive:** `handoff/caliper-X3.zip`
- **Next prompt:** `X4` (`platform, install, portability`)
