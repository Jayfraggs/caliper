# Report: X4 Platform, install, and portability

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (`proof/x4` built for G-1..G-10; local Linux run passed **25/27** incl. S-A/S-I plain-Click fix — 2 genuine findings `X4-1`, `X4-2` kept failing for X10; **20× CI flake run `51374500324` running on GitHub Actions**)
- **Main CI workflow (`0917510`, authorized CI-only change):** Added `flake_runs` and `flake_language` inputs + dedicated 3-OS `flake` job to `.github/workflows/proof-matrix.yml` and dispatched run [`51374500324`](https://github.com/Jayfraggs/caliper/actions/runs/51374500324) (`go × 20` on Linux/macOS/Windows).
- **X3 CI (`6681b57`, run [`51313144250`](https://github.com/Jayfraggs/caliper/actions/runs/51313144250)):** **24/24** X2 scenario cells consistent (Windows C++ `NOMINMAX` verified fixed!); caught **Finding X3-7** (Windows `cp1252` `UnicodeEncodeError` in `history trends`) and plain-Click `--help` parsing in S-A/S-I (fixed on `proof/x4`).
- **Built:** `tests/proof/platform/test_x4_{install,shells_console,paths,locale_time,git_states,fresh_user,os_specific,portability_local}.py`, `proof/portability_store.py`, `proof/docker/Dockerfile.alpine`, `.github/workflows/proof-portability.yml` (3×3 produce×consume + Alpine musl).
- **Gates:** `ruff format --check` pass (`198` files) / `ruff check` pass / `mypy --strict src` pass (`121` files) / `proof.lint` pass (`81` test funcs, `25` fixtures, **`68/75` reqs covered**, `7` uncovered: `F12, G10, P4, P6, Q3, Q8, Q9`).
- **New findings (for X10):** **X4-1** (`caliper init` unhandled `PermissionError` traceback on RO dir) and **X4-2** (`caliper benchmark new --name bench-café` unhandled `ValidationError` traceback).
- **Not verified:** 3×3 portability + Alpine CI workflow (`.github/workflows/proof-portability.yml` needs to be placed on `main` to dispatch) and final X4 CI run across Linux/macOS/Windows (dispatching after commit/push).

## Definition-of-done checklist

- [x] Groups G-1 to G-10 implemented with correct `os_scope` / `not-applicable` markers; zero bare `pytest.skip()`.
- [~] Install methods × Python versions × dependency extremes: wheel, sdist, editable, `python -m caliper`, and uninstall cleanliness verified locally on Linux 3.12 (`pipx`/`uv` absent reported via `assert_expected_unsupported`). Multi-Python CI runs via `proof-matrix.yml` (`areas=platform`).
- [~] The 3 × 3 portability grid (`proof/portability_store.py` + `.github/workflows/proof-portability.yml`) and Alpine musl Dockerfile (`proof/docker/Dockerfile.alpine`) built; local produce/consume cross-OS env test passes; CI grid NOT RUN yet (workflow not yet on `main`).
- [x] Every path/locale/shell/git trap has an observed, documented result (`X4-1`, `X4-2`, `X3-7` recorded in `docs/proof/findings-during-build.md`).

## Evidence

### Local gates & X4 platform run (`Linux x86_64`, Python `3.12.16`)
```text
198 files already formatted
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 81 | Fixtures validated: 25 | Covered requirements: 68 | Uncovered: 7
Uncovered requirements (must be empty by X8): F12, G10, P4, P6, Q3, Q8, Q9
proof.lint: OK
```
- Initial run of `test_x4_*.py` + updated `test_sa_cli_surface.py` + `test_si_skill_package.py`: **`24 passed, 3 failed`** (`143.57s`).
  - `test_x4_install.py::test_install_editable_and_uv_or_pipx_if_available` fixed (dropped `--no-build-isolation` in clean venv) and re-verified separately.
  - `test_x4_paths.py::test_read_only_parent_returns_clear_error_without_traceback` → **Finding X4-1** (`PermissionError` traceback).
  - `test_x4_shells_console.py::test_pythonutf8_zero_with_non_ascii_benchmark_name` → **Finding X4-2** (`ValidationError` traceback on `bench-café`).
- S-A (`4/4`) and S-I (`3/3`) plain-Click + Rich `--help` parser fix passed locally.

### X3 CI (`6681b57`, run [`51313144250`](https://github.com/Jayfraggs/caliper/actions/runs/51313144250))
- **X2 scenario cells (`24/24`):** ALL 24 cells consistent (`windows-x64--cpp--py3.12` now `10 pass, 1 fail (X2-1), 1 expected-unsupported, 1 not-applicable`!).
- **X3 conformance cells (`3/3` OSes):** `54 pass, 16 fail, 1 expected-unsupported, 1 not-applicable` on Linux, macOS, and Windows — caught **Finding X3-7** (Windows `cp1252` `UnicodeEncodeError` on `▄` in `history trends`) and minimal-venv plain-Click `--help` format (fixed on `proof/x4`).

### 20× Timing Flake CI (`main` `0917510`, run [`51374500324`](https://github.com/Jayfraggs/caliper/actions/runs/51374500324))
- Dispatched with `areas=flake`, `flake_runs=20`, `flake_language=go`, `product_ref=proof/x3`, `suite_ref=proof/x3`. Status: in progress at report write time.

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| `windows-x64--cpp--py3.12` `NOMINMAX` fix | Verified | Confirmed in CI run `51313144250` — all `24/24` X2 scenario cells consistent |
| X4 G-1..G-10 suite built & run on Linux | Verified | 25/27 pass (after fixing editable install flag); 2 genuine bugs (`X4-1`, `X4-2`) |
| S-A & S-I plain-Click `--help` fix | Verified | 7/7 pass locally; queued for CI verification on `proof/x4` |
| X2 20× flake CI run (`51374500324`) | In progress | Dispatched on Linux, macOS, Windows (`go × 20`) |
| 3×3 cross-OS portability grid & Alpine container | NOT RUN (workflow added) | `.github/workflows/proof-portability.yml` built on `proof/x4` |

## Handoff

- **Branch:** `proof/x4` (from `proof/x3` at `6681b57`; `main` at `0917510` with CI-only `flake_runs` change)
- **Archive:** `handoff/caliper-X4.zip`
- **Next prompt:** `X5` (`chaos and robustness`)
