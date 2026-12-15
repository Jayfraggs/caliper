# Stage report: P2 Project Intelligence

## TL;DR

- **Verdict:** complete with gaps (Windows/macOS, Python 3.11/3.13, and CI execution unverified)
- **Built:** `caliper inspect [--deep] [--save]` and `caliper integrations`, bounded symlink/XML-safe `FileIndex`, 8 ecosystem detectors + generic fallback, monorepo discovery, extended hardware/runtime/Git inspection, 12 fixture projects, 20 new tests (60 total), and `docs/project-detection.md`.
- **Gates:** `ruff check` pass; `ruff format --check` pass (42 files); `mypy --strict src` pass (34 files); `pytest -q` 60/60 pass; `validate_package.py` 29/29; `check_repo_docs.py` 4/4; `check_identity.py` pass; live `caliper inspect` verified on this repo + 3 fixtures.
- **Not verified:** Windows/macOS (`sysctl`, `PROCESSOR_IDENTIFIER`, `PureWindowsPath` in real OS), Python 3.11/3.13, and GitHub Actions CI.
- **Needs you:** Push `v2/p2` (`git push -u origin v2/p2`) if you want CI to run; otherwise proceed to P3.

## Definition-of-done checklist

- [x] Eight ecosystem detectors (Python, Rust, JS, TS, Java, C/C++, Go, .NET) plus generic fallback, each with fixtures and tests.
- [x] No-code-execution canary test passes; symlink and cycle traps pass; XML DOCTYPE/ENTITY hardening test passes.
- [x] Findings carry confidence and evidence; conflicts and ambiguity are reported; caps are reported.
- [x] Monorepo roots discovered and reported separately.
- [x] Environment and git inspection degrade gracefully (git absent, missing fields as `null` + reason).
- [x] `inspect` read-only by default; `--save` and `init` persist deterministic `project_id` in `.caliper/project.json`.
- [x] Capability statuses use the seven-state vocabulary; unavailable ≠ failed; `caliper integrations` lists them.
- [x] Docs accurate and consistency-tested; all Linux Python 3.12 gates green.

## Evidence

### 1. Quality gates (`2026-12-15`)

```
All checks passed!
42 files already formatted
Success: no issues found in 34 source files
............................................................             [100%]
60 passed in 14.54s
29/29 checks passed. Markdown files: 60; total files: 62.
4/4 checks passed. Markdown files checked: 24.
Identity check passed (0 forbidden hits, 1 warning(s)).
```

### 2. Live `caliper inspect` runs (`2026-12-15`)

- `caliper inspect --json | python3 -m json.tool`: valid JSON (`schema_version: "1.0"`, `project_id: "proj-58783b218b78"`, `ecosystems: ["python"]`, `truncated: false`).
- `caliper inspect --project tests/fixtures/python_proj`: detected `python`, `pytest`, `pytest-benchmark`, `hatchling.build`, `uv`, missing `pytest-benchmark`.
- `caliper inspect --project tests/fixtures/rust_proj`: detected `rust`, `cargo`, `cargo-bench`, `criterion`.
- `caliper inspect --project tests/fixtures/monorepo`: discovered `.`, `crates/core`, and `web` roots separately.

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| 8 ecosystem detectors, generic fallback, monorepo, canary, symlink/cycle traps, XML DOCTYPE rejection, `inspect`/`integrations` CLI | Verified | 60/60 pytest pass + live CLI runs on Linux Python 3.12 |
| Extended environment (`sysctl` macOS, `PROCESSOR_IDENTIFIER` Windows) | NOT RUN | Linux-only machine |
| Python 3.11 / 3.13 & GitHub Actions CI | NOT RUN | Not installed locally / CI not pushed |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- Python: `3.12.16`
- Detected runtimes on PATH: `git`, `node`, `rustc`, `cargo`, `go`, `java`, `dotnet`, `gcc`, `clang`

## Deviations and new decisions

- **D-27 (updated):** Layering refined to L0–L9 (`detection` at L5 strictly above `environment` at L4).

## Known gaps and risks

1. Windows/macOS and Python 3.11/3.13 remain unverified until CI runs.
2. `build.gradle` and `CMakeLists.txt` use cautious text heuristics (`low` confidence) rather than full Gradle/CMake parsers.

## Handoff

- Branch: `v2/p2` (local only; not pushed)
- Archive: `handoff/caliper-P2.zip` created with `git archive --format=zip -o handoff/caliper-P2.zip HEAD`
- Next stage: P3 (`v2/p3`).
