# Stage report: P3 Benchmark Core

## TL;DR

- **Verdict:** complete with gaps (Windows/macOS, Python 3.11/3.13, and CI execution unverified)
- **Built:** Schema `1.0` benchmark/baseline models, pure stdlib statistics (`summarize_samples`, withheld percentiles, Student-t & seeded bootstrap median CIs, Tukey/MAD/zero-MAD outliers, drift & warmup checks), config `1.1` + `1.0 -> 1.1` migration, reliability flags, `EnvironmentRecord` comparability, `BenchmarkStore`, immutable baselines with supersession, neutral `compare_runs`, `caliper validate` recomputation/hash checks, 13 new tests (73 total), and `docs/measurement-methodology.md`.
- **Gates:** `ruff check` pass; `ruff format --check` pass (53 files); `mypy --strict src` pass (43 files); `pytest -q` 73/73 pass (including `slow` coverage study); `validate_package.py` 29/29; `check_repo_docs.py` 4/4; `check_identity.py` pass.
- **Not verified:** Windows/macOS, Python 3.11/3.13, and GitHub Actions CI.
- **Needs you:** Run `reusable/STAGE-REVIEW.md` on `v2/p3` in a fresh session (recommended before P4), or push `v2/p3`.

## Definition-of-done checklist

- [x] Models, definitions (`templates/benchmark.yaml`) and run records versioned (`1.0`); raw and summary separated; summaries recomputable via `caliper validate`.
- [x] Statistics tested against stdlib `statistics` and published NIST Student-t tables; percentile & CI withholding rules enforced; seeded bootstrap deterministic.
- [x] Coverage study run and honestly reported (`Normal`: 96.2% mean / 93.2% median; `LogNormal`: 87.8% mean [undercovers] / 96.4% median; `Slash` heavy-tailed: 94.8% median).
- [x] All reliability flags implemented with tests; no sample ever dropped.
- [x] Environment records and comparability classifier tested (`identical`, `compatible`, `different`, `unknown`), including each hard-difference field.
- [x] Store and baselines immutable by construction; supersession works; raw tampering and crash recovery tested.
- [x] Informational comparison contains no verdict language (`PASS`/`FAIL`/`WARNING`/`INCONCLUSIVE`/`BLOCKED` absent, tested).
- [x] Config migration `1.0 -> 1.1` real, backed up, tested.
- [x] Methodology doc (`docs/measurement-methodology.md`) complete with limitations; all Linux Python 3.12 gates green.

## Evidence

### 1. Quality gates (`2026-12-15`)

```
All checks passed!
53 files already formatted
Success: no issues found in 43 source files
........................................................................ [ 98%]
.                                                                        [100%]
73 passed in 16.17s
29/29 checks passed. Markdown files: 60; total files: 62.
4/4 checks passed. Markdown files checked: 28.
Identity check passed (0 forbidden hits, 1 warning(s)).
```

### 2. Empirical coverage study (`500` trials, `n=25`, `resamples=500`, `seed=2026`)

```
normal_mean=0.962 normal_med=0.932 lognorm_mean=0.878 lognorm_med=0.964 heavy_med=0.948
```

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| Pure statistics, withholding, Student-t & seeded bootstrap CIs, reliability flags, env comparability, `BenchmarkStore`, baselines, `validate` | Verified | 73/73 pytest pass on Linux Python 3.12 |
| Windows/macOS, Python 3.11/3.13, GitHub Actions CI | NOT RUN | Linux-only machine / CI not pushed |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- Python: `3.12.16` (`numpy` and `scipy` absent)

## Deviations and new decisions

- None in P3.

## Known gaps and risks

1. **No process execution yet:** Benchmark execution and adapters arrive in P4.
2. **Windows/macOS and Python 3.11/3.13 unverified** until CI runs.

## Handoff

- Branch: `v2/p3` (local only; not pushed)
- Archive: `handoff/caliper-P3.zip` created with `git archive --format=zip -o handoff/caliper-P3.zip HEAD`
- Next stage: Run `reusable/STAGE-REVIEW.md` on `v2/p3` (recommended), then proceed to P4 (`v2/p4`).
