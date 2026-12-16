# Stage report: P5 Profiling Engine

## TL;DR

- **Verdict:** complete with gaps (`py-spy`, `perf`, `cargo-flamegraph`, `samply` absent on machine; Windows/macOS and CI unverified)
- **Built:** Profiling models (`ProfileRecord` schema `1.0`), `ProfilerAdapter` interface & `ProfilerRegistry`, `cprofile`, `tracemalloc`, `node-cpuprof`, `py-spy`, `perf`, `cargo-flamegraph`, `samply`, `generic` adapters (+4 deferred), `ProfilingEngine` with byte-for-byte preservation & Markdown/JSON reports, `caliper profile`, config `1.2` (`1.1 -> 1.2` migration), `BenchmarkStore` isolation against `prof-*` IDs, 7 new tests (87 total), and `docs/profiling.md`.
- **Gates:** `ruff check` pass; `ruff format --check` pass (80 files); `mypy --strict src` pass (68 files); `pytest -q` 87/87 pass; `validate_package.py` 29/29; `check_repo_docs.py` 4/4 (35 docs); `check_identity.py` pass.
- **Not verified:** Real `py-spy`, `perf`, `cargo-flamegraph`, `samply` binaries (absent on devbox); Windows/macOS, Python 3.11/3.13, and CI.
- **Needs you:** None (proceed to P6 or push `v2/p5`).

## Definition-of-done checklist

- [x] Adapter interface and registry; capability statuses honest (`real_tool_verified` vs `real tool NOT RUN`).
- [x] `cprofile`, `tracemalloc`, `node-cpuprof`, and `generic` real-verified; `py-spy` and `perf` fixture-tested; `cargo-flamegraph` and `samply` documented.
- [x] Original output preserved byte-for-byte (SHA-256 verified in tests).
- [x] Overhead disclosed in every output form; no scoring; profile data rejected by `BenchmarkStore.get_run` / `benchmark compare`.
- [x] `caliper profile --target src/` prints a safe plan without executing anything.
- [x] Config `1.2` (`1.1 -> 1.2`) migration real and tested; docs accurate; all Linux Python 3.12 gates green.

## Evidence

### 1. Quality gates (`2026-12-15`)

```
All checks passed!
80 files already formatted
Success: no issues found in 68 source files
87 passed in 35.93s
29/29 checks passed. Markdown files: 60; total files: 62.
4/4 checks passed. Markdown files checked: 35.
Identity check passed (0 forbidden hits, 1 warning(s)).
```

### 2. Live `caliper profile` checks (`2026-12-15`)

- `caliper profile --list-tools`: lists `cprofile`, `tracemalloc`, `node-cpuprof`, `generic` (`available`), `py-spy`, `perf`, `cargo-flamegraph`, `samply` (`unavailable`), plus `go-pprof`, `jfr`, `nsight`, `valgrind`.
- `caliper profile --target src/`: prints safe plan (`not executed — ambiguous target`) and exits `0`.

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| `cprofile`, `tracemalloc`, `node-cpuprof`, `generic`, byte-for-byte preservation, overhead disclosure, `caliper profile`, config `1.2`, benchmark isolation | Verified | Executed real tools and CLI tests on Linux Python 3.12 |
| `py-spy` (speedscope + ptrace error), `perf` (folded stacks + `perf_event_paranoid`) | Partially verified | Fixture-tested; real binaries absent on devbox (`NOT RUN`) |
| `cargo-flamegraph`, `samply`, Windows/macOS, Python 3.11/3.13, CI | NOT RUN | Tools absent / Linux-only machine / CI not pushed |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux` (`perf_event_paranoid=2`)
- Python: `3.12.16` (`cProfile`, `tracemalloc`), Node `v22.23.5` (`--cpu-prof`)

## Deviations and new decisions

- `profiling.preserve_original_output` accepts only `True` (`Literal[True] = True`).

## Known gaps and risks

1. Real `py-spy`, `perf`, `cargo-flamegraph`, and `samply` binaries could not be executed here.
2. Windows/macOS and Python 3.11/3.13 remain unverified until CI runs.

## Handoff

- Branch: `v2/p5` (local only; not pushed)
- Archive: `handoff/caliper-P5.zip` created with `git archive --format=zip -o handoff/caliper-P5.zip HEAD`
- Next stage: P6 (`v2/p6`).
