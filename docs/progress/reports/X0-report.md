# Report: X0 Foundations: matrix, harness, result schema, provisioning canary

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete with gaps (all local gates green; first GitHub CI run NOT RUN because push was not authorized)
- **Built:** Isolated proof layout (`-m proof`), pinned 35-cell matrix (`proof/matrix.yaml`), 75-row `proof/requirements.yaml`, JSON Schemas, redaction helper, dev-only pytest plugin, provisioning canary, aggregator, hygiene linter, local runner, SHA-pinned `proof-matrix.yml`, verified GitHub facts, and cost estimate.
- **Gates:** `ruff` pass (`171 files`) / `mypy --strict src` pass (`121 files`) / `pytest -q` pass (`238 passed, 1 skipped, 3 deselected`) / `proof.lint` pass (`3` tests, `8` reqs covered, `67` uncovered) / docs `4/4` / identity `0` forbidden / artifact sizes pass (`whl 394,575 B`, `200` files, `sdist 339,303 B`).
- **Not verified:** First GitHub Actions execution of `.github/workflows/proof-matrix.yml` across Windows/macOS/Linux (and canary runners).
- **Needs you:** Authorize pushing `proof/x0` and dispatching `proof-matrix.yml` with `areas=canary`, then review `docs/proof/cost-estimate.md` (free on `Jayfraggs/caliper` because repo is `PUBLIC`).

## Definition-of-done checklist

- [x] Matrix schema, plugin, aggregator, lint and redaction implemented and unit-tested (`tests/test_proof_harness.py`, `7 passed`).
- [x] Canary proves OS, Python, installed-artifact identity and tool versions per cell and fails on any missing declared tool (`test_canary_fails_on_missing_declared_tool_never_skips` + strict clean-venv built-wheel run `3 passed`).
- [x] Workflow plans cells, builds once, tests the installed wheel, aggregates, and detects missing cells (`.github/workflows/proof-matrix.yml`, YAML-validated; NOT RUN on GitHub).
- [x] Cost estimate written (`docs/proof/cost-estimate.md`); GitHub facts verified and recorded (`docs/proof/github-facts.md`, `2026-12-23`).
- [ ] First CI run recorded — honestly **NOT RUN** in `docs/proof/first-run.md` (push of `proof/x0` was not authorized in the launch prompt).

## Evidence

### Baseline product gates (before X0 edits)
```text
All checks passed!
159 files already formatted
Success: no issues found in 121 source files
231 passed, 1 skipped in 109.70s (0:01:49)
```

### Final static gates, lint, docs, identity, collect-only
```text
$ .venv/bin/ruff format --check . && .venv/bin/ruff check . && .venv/bin/mypy --strict src && .venv/bin/python -m proof.lint && .venv/bin/python scripts/check_repo_docs.py && .venv/bin/python scripts/check_identity.py && .venv/bin/pytest -m proof --collect-only -q
171 files already formatted
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 3 | Covered requirements: 8 | Uncovered: 67
Uncovered requirements (must be empty by X8): A1, A2, A3, B1, B10, B11, B12, B13, B14, B15, B16, B17, B2, B3, B4, B5, B6, B7, B8, B9, F1, F11, F12, F14, F15, F4, F5, F6, F7, F8, F9, G1, G10, G11, G2, G3, G4, G5, G6, G7, G8, G9, P1, P2, P3, P4, P5, P6, P7, P8, P9, Q3, Q4, Q5, Q7, Q8, Q9, S1, S10, S2, S3, S4, S5, S6, S7, S8, S9
proof.lint: OK
PASS  required root files exist
PASS  all relative links and anchors in root and docs resolve
PASS  README references assets/caliper.jpeg
PASS  no local absolute paths in root and docs
4/4 checks passed. Markdown files checked: 151.
Identity check passed (0 forbidden hits, 1 warning(s)).
tests/proof/canary/test_provisioning_canary.py::test_runner_os_arch_and_python
tests/proof/canary/test_provisioning_canary.py::test_caliper_resolves_to_installed_wheel
tests/proof/canary/test_provisioning_canary.py::test_cell_tools_present_and_meet_minimum_versions
3/242 tests collected (239 deselected) in 0.70s
```

### Full unit suite (default `pytest -q` excludes all proof tests)
```text
$ .venv/bin/pytest -q
238 passed, 1 skipped, 3 deselected in 109.37s (0:01:49)
```

### Proof harness tests (incl. broken-tool canary failure & wheel/sdist exclusion)
```text
$ .venv/bin/pytest -q tests/test_proof_harness.py
.......                                                                  [100%]
7 passed in 6.61s
```

### Local 8-language canary + artifact budgets + strict clean-venv built-wheel canary
```text
$ .venv/bin/python -m proof.run --local --areas canary --languages python,javascript,typescript,java,csharp,cpp,go,rust --allow-editable
(8 cells x 3 tests = 24 passed; aggregated cleanly with redaction scan)

{
  "wheel_name": "caliper_perf-2.0.0rc1-py3-none-any.whl",
  "wheel_bytes": 394575,
  "wheel_file_count": 200,
  "sdist_name": "caliper_perf-2.0.0rc1.tar.gz",
  "sdist_bytes": 339303
}
============================== 3 passed in 0.32s ===============================
=== STRICT WHEEL CANARY OK ===
test_runner_os_arch_and_python -> pass tools= {}
test_caliper_resolves_to_installed_wheel -> pass tools= {}
test_cell_tools_present_and_meet_minimum_versions -> pass tools= {'python': '3.12.16'}
```

## Claims table

| Claim | Label (Verified / Partially verified / Documented / NOT RUN) | What was and was not tested |
|---|---|---|
| Default `pytest -q` collects zero proof tests; `-m proof` collects only proof tests | Verified | `238 passed, 1 skipped, 3 deselected` and `3/242 tests collected (239 deselected)` |
| Wheel and sdist exclude `proof/`, `tests/proof/`, `fixtures/proof/`, `docs/`, `proof-matrix.yml`, `tests/test_proof_harness.py` | Verified | Built wheel/sdist inspected in `test_wheel_and_sdist_exclude_proof_suite` + `check_artifact_sizes.py` |
| Redaction helper scrubs hostile usernames, paths, tokens, emails, env secrets, and caps size | Verified | `test_redact_text_scrubs_hostile_inputs_and_caps_size` + `aggregate_results` leak scan |
| Canary fails on missing declared tool (never skips) | Verified | `test_canary_fails_on_missing_declared_tool_never_skips` |
| Canary verifies built wheel under `site-packages` and `caliper --version` | Verified | Clean temp venv installed from `dist/*.whl` (no `--allow-editable`): `3 passed` |
| Aggregator validates schemas, rejects duplicate/missing cells and unredacted leaks | Verified | `test_aggregate_merges_valid_and_rejects_malformed_duplicate_missing` |
| `proof-matrix.yml` pins all actions to full commit SHAs, least-privilege permissions, no PR triggers | Verified | SHAs resolved via `gh api`; YAML parsed and verified |
| GitHub-hosted runner execution (Linux/Windows/macOS, 35 cells) | NOT RUN | Push of `proof/x0` not authorized |
| Local Linux provisioning for all 8 languages | Verified | `python 3.12.16`, `node v22.23.5`, `java 21`, `dotnet 10.0.115`, `go 1.24.3`, `cargo 1.100.0`, `gcc 13.3.0`, `cmake 3.28.3` |

## Platforms and tool versions actually exercised

- **Linux devbox (`x86_64`):** Python `3.12.16`, Node `v22.23.5`, OpenJDK `21.0.13.0.3`, .NET `10.0.115`, Go `1.24.3`, Cargo `1.100.0`, GCC `13.3.0`, CMake `3.28.3`, Git.
- **Windows / macOS / ARM64:** **NOT RUN** (CI only per D-50).

## Deviations and new decisions (also in `docs/decisions.md`)

- Copied **D-50** through **D-67** into `docs/decisions.md`.
- Added **D-68**: extracted proof pack resides at `docs/caliper-proof-pack/` (excluded via `.git/info/exclude`, matching D-25).
- Added `pythonpath = ["."]` and `--import-mode=importlib` in `pyproject.toml` so `tests/proof/` never shadows root `proof/` during pytest collection.
- Loaded `proof.plugin` explicitly via `-p proof.plugin` instead of `pytest_plugins` inside `tests/proof/conftest.py` (pytest 8+ forbids `pytest_plugins` in non-top-level conftest files).
- Excluded `docs/**` and `tests/test_proof_harness.py` from `[tool.hatch.build.targets.sdist]` because Hatchling auto-included `docs/caliper-*-pack/README.md` (which pushed sdist to `349,327 B` > `340,000 B` budget); after excluding, sdist dropped to `339,303 B`.
- Fixed `test_caliper_resolves_to_installed_wheel` to locate `caliper(.exe)` next to un-resolved `Path(sys.executable).parent` so unactivated venv invocations work (and prepended `.proof-venv/bin` / `Scripts` to `PATH` in `proof-matrix.yml`).

## Known gaps and risks (most serious first; label suspicions as suspicions)

1. **`proof-matrix.yml` has not run on GitHub yet.** Windows/macOS toolchain provisioning (`cmake`/MSVC/Xcode `clang`, `setup-*` v6/v7 SHA pins) is unverified on hosted runners until first canary dispatch.
2. **Sdist size headroom is tight (`339,303 / 340,000 B`).** Adding new non-proof tests under `tests/` could exceed the `340 KB` sdist budget unless the budget is reviewed or non-runtime tests are excluded.
3. **67 of 75 requirements remain uncovered** (expected in X0; X1a–X8 fill them; `proof.lint` prints the exact remaining list).
4. **No live `proof-matrix.yml` timing measurements yet:** `docs/proof/cost-estimate.md` uses estimated job minutes (though `Jayfraggs/caliper` is `PUBLIC`, so standard runners are `$0.00`).

## Handoff

- **Branch:** `proof/x0` (branched from `v2/cleanup` at `8153fe3`).
- **Commits:** `dc1fedf`, `8699cf9`, `7301401`, `4761ec2`, plus final X0 report/fixes commit.
- **Archive:** `handoff/caliper-X0.zip` (generated with `git archive --format=zip -o handoff/caliper-X0.zip HEAD`).
- **Next prompt:** `X1a` (`fixtures/proof/` part A) — or optionally authorize pushing `proof/x0` and running `proof-matrix.yml` (`areas=canary`) first to verify all 35 hosted cells.
