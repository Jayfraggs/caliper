# Stage report: P4 Benchmark Runner, Adapters, CLI (`2.0.0a1` Alpha)

## TL;DR

- **Verdict:** complete with gaps (`criterion` and `benchmarkjs` are fixture-tested only; Windows/macOS, Python 3.11/3.13, and CI unverified)
- **Built:** `BenchmarkExecutor` (correctness gate, run lock, crash recovery, partial-sample preservation), 6 adapters (`generic`, `node-protocol`, `pytest-benchmark`, `pyperf`, `criterion`, `benchmarkjs`) + 3 deferred D-09 entries, `caliper benchmark` & `caliper baseline` CLI groups, `2.0.0a1` wheel/sdist, docs, and `docs/audits/benchmark-engine-audit.md`.
- **Gates:** `ruff check` pass; `ruff format --check` pass (66 files); `mypy --strict src` pass (55 files); `pytest -q` 80/80 pass; `validate_package.py` 29/29; `check_repo_docs.py` 4/4 (33 docs); `check_identity.py` pass; clean-venv `2.0.0a1` smoke + Typer `0.12.5` pass.
- **Not verified:** Real `cargo bench` (Criterion), real `npm install benchmark` (`benchmark.js`), Windows/macOS, Python 3.11/3.13, and GitHub Actions CI.
- **Needs you:** Push `v2/p4` (`git push -u origin v2/p4`), report Windows/macOS CI results, then tag `v2.0.0a1` yourself.

## Definition-of-done checklist

- [x] Full lifecycle with correctness gate, timeouts, cancellation, partial preservation, lock, crash recovery, each tested with real subprocesses.
- [x] Generic, node-protocol, pytest-benchmark, pyperf verified against real tools; Criterion and benchmark.js implemented and labelled "fixture-tested, real tool NOT RUN".
- [x] Settings mapping (`exact`/`minimum`) recorded per run and shown to the user.
- [x] `benchmark` and `baseline` CLI complete, spec examples (`--suite core`, `--name ...`) work, tested on Typer `0.12.5` and `0.29.3`.
- [x] Exit codes 3, 5, 6, 7, 8, 9 each demonstrated by a test.
- [x] Docs, audit, changelog honest; consistency tests pass; all Linux Python 3.12 gates green.
- [x] `2.0.0a1` built and smoke-tested from a clean venv; not tagged, not pushed.

## Evidence

### 1. Quality gates (`2026-12-15`)

```
All checks passed!
66 files already formatted
Success: no issues found in 55 source files
80 passed in 29.90s
29/29 checks passed. Markdown files: 60; total files: 62.
4/4 checks passed. Markdown files checked: 33.
Identity check passed (0 forbidden hits, 1 warning(s)).
```

### 2. Clean-venv `2.0.0a1` smoke & Typer `0.12.5` (`2026-12-15`)

```
Successfully built caliper_perf-2.0.0a1.tar.gz and caliper_perf-2.0.0a1-py3-none-any.whl
caliper 2.0.0a1
Initialized Caliper in /tmp/tmp.jiQ0a2u3AX/.caliper (project_id=proj-c308456b310b)
Created benchmark definition: .../smoke.yaml (adapter=generic)
Created baseline base-01a27be59532e5ae6c08 for smoke (run=run-01a27be57bd763052a6d)
Comparing run-01a27be57bd763052a6d -> run-01a27be598dbd664b9d2 (definition match: True)
  duration_ms: median 15.90% lower (lower is better) (n=20 vs 20)
Validation passed: configuration and stored data are valid.
[typer==0.12.5] Run run-01a27be5c4772f871f1b (smoke): status=completed
```

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| `generic`, `node-protocol`, `pytest-benchmark 5.3.1`, `pyperf 2.11.0`, lifecycle, exit codes 3/5/6/7/8/9, `2.0.0a1` wheel smoke, Typer 0.12.5 & 0.29.3 | Verified | Executed real tools and CLI in tests and clean venv on Linux Python 3.12 |
| `criterion` and `benchmarkjs` | Partially verified | Fixture-tested (`sample.json`, `benchmarkjs.json`, `NODE_OPTIONS` quoting); real `cargo bench` / `npm install benchmark` NOT RUN |
| Windows/macOS, Python 3.11/3.13, GitHub Actions CI | NOT RUN | Linux-only machine / CI not pushed |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- Python: `3.12.16`
- Real tools: `pytest-benchmark 5.3.1`, `pyperf 2.11.0`, `node v22.23.5`, `typer 0.12.5` & `0.29.3`

## Deviations and new decisions

- None in P4.

## Known gaps and risks

1. `criterion` and `benchmarkjs` real-tool runs remain unexecuted (`real tool NOT RUN`).
2. Windows/macOS and Python 3.11/3.13 remain unverified until CI runs.

## Handoff

- Branch: `v2/p4` (local only; not pushed, not tagged)
- Archive: `handoff/caliper-P4.zip` created with `git archive --format=zip -o handoff/caliper-P4.zip HEAD`
- Next stage: Push `v2/p4`, report Windows/macOS CI results, tag `v2.0.0a1` yourself, run `reusable/STAGE-REVIEW.md`, then proceed to P5 (`v2/p5`).
