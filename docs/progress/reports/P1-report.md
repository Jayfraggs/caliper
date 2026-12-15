# Stage report: P1 Toolkit Foundation

## TL;DR

- **Verdict:** complete with gaps (Python 3.11/3.13, Windows/macOS, and CI execution require user push)
- **Built:** `caliper-perf` (`2.0.0.dev0`) package, strict `1.0` config + migrations, atomic locked `JsonStorage`, `CommandRunner`, `SafetyPolicy`, `environment` + `CapabilityRegistry`, `init`/`validate`/`doctor`/`--version` CLI, 40 tests, docs, and CI workflows.
- **Gates:** `ruff check` pass; `ruff format --check` pass; `mypy --strict src` pass (25 files); `pytest -q` 40/40 pass (both latest deps and min deps); `validate_package.py` 29/29; `check_repo_docs.py` 4/4; `check_identity.py` pass; `python -m build` + clean-venv wheel CLI pass.
- **Not verified:** Python 3.11/3.13, Windows/macOS, and GitHub Actions CI (CI has never executed).
- **Needs you:** Push `v2/p1` (`git push -u origin v2/p1`) to run GitHub Actions and report Windows/macOS CI results.

## Definition-of-done checklist

- [x] Package installs from source and from a built wheel; `caliper` works; `python -m caliper` supported.
- [x] `init`, `validate`, `doctor`, `--version` implemented, documented, tested; no stubs.
- [x] Config strict and versioned; migration framework tested with synthetic migrations including failure and backup.
- [x] Storage atomic, locked, corruption-aware; concurrency tested with real multiprocessing processes.
- [x] `CommandRunner` is the only subprocess path (AST test proves it); tree-kill and cancellation tested with real children.
- [x] Safety policy enforces what it can; `docs/safety.md` says plainly what it cannot.
- [x] Exit codes 0 to 9 registered, documented, tested.
- [x] Layering and docs-consistency tests pass.
- [x] CI workflows written; this report states they have **not** run.
- [x] All Linux Python 3.12 gates green; Python 3.11/3.13, Windows, and macOS marked unverified.

## Evidence

### 1. Ruff, Mypy, Pytest (Python 3.12.16, latest deps, `2026-12-15`)

```
All checks passed!
31 files already formatted
Success: no issues found in 25 source files
40 passed in 4.28s
```

### 2. Minimum-dependency run (`typer==0.12.5`, `click==8.1.8`, `pydantic==2.5.3`, `pyyaml==6.0.1`, `2026-12-15`)

```
........................................                                 [100%]
40 passed in 4.57s
```

### 3. Build + clean-venv wheel CLI quick start (`2026-12-15`)

```
Successfully built caliper_perf-2.0.0.dev0.tar.gz and caliper_perf-2.0.0.dev0-py3-none-any.whl
caliper 2.0.0.dev0
[dry-run] create directory tree under /tmp/tmp.Hdu2jLo4Is/.caliper
Initialized Caliper in /tmp/tmp.Hdu2jLo4Is/.caliper (project_id=proj-01a27ba636d2cda5b111)
Validation passed: configuration and stored data are valid.
```

### 4. Skill, repo docs, and identity checks (`2026-12-15`)

- `validate_package.py`: `29/29 checks passed. Markdown files: 60; total files: 62.`
- `check_repo_docs.py`: `4/4 checks passed. Markdown files checked: 22.`
- `check_identity.py`: `Identity check passed (0 forbidden hits, 1 warning(s)).`
- PyPI availability (`https://pypi.org/pypi/caliper-perf/json`): HTTP `404` (free).

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| Core package, CLI, config, storage, `CommandRunner`, `SafetyPolicy`, layering/doc tests on Linux Python 3.12 | Verified | 40/40 pytest pass on latest deps and min deps (`typer==0.12.5`, `click==8.1.8`, `pydantic==2.5.3`, `pyyaml==6.0.1`); wheel build & clean-venv CLI verified |
| Python 3.11 and 3.13 | NOT RUN | Not installed in local `pyenv` |
| Windows and macOS behavior (`msvcrt`, `taskkill /T /F`, `PATHEXT`) | NOT RUN | Linux-only build machine |
| GitHub Actions CI workflows (`tests.yml`, `lint.yml`) | Documented / NOT RUN | YAML syntax validated and commands run locally on Linux; CI has never executed |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- Python: `3.12.16`
- Tested latest deps: `typer 0.29.3`, `pydantic 2.14.4`, `pyyaml 6.0.5`, `pytest 9.2.0`, `ruff 0.17.7`, `mypy 2.4.1`
- Tested minimum deps: `typer 0.12.5`, `click 8.1.8`, `pydantic 2.5.3`, `pyyaml 6.0.1`

## Deviations and new decisions

- **D-27:** Refined `docs/architecture.md` from L0–L7 to L0–L8 so `safety` and `integrations` sit at L2 strictly above `config`/`storage` (L1) and below `execution` (L3) / `environment` (L4).
- **PyYAML lower bound:** Bumped `pyyaml` minimum from `6.0` to `6.0.1` because `pyyaml==6.0` fails to build from sdist on Python 3.12.

## Known gaps and risks

1. **CI never executed:** Push `v2/p1` to exercise Windows, macOS, and Python 3.11/3.13 matrices.
2. **Windows-specific code paths:** `msvcrt` locking, `OpenProcess` PID check, `PATHEXT`, and `taskkill /T /F` are guarded by `sys.platform == "win32"` and unverified until Windows CI runs.

## Handoff

- Branch: `v2/p1` (local only; not pushed)
- Archive: `handoff/caliper-P1.zip` created with `git archive --format=zip -o handoff/caliper-P1.zip HEAD`
- Next stage: Push `v2/p1` and report Windows/macOS CI results; then proceed to P2 (`v2/p2`).
