# V1.0.0 Audit Report

**Date:** 2026-12-15  
**Baseline commit:** `0dbe3ec30558be4c8c87e9c6047eb4bbec366dd0` (with T1 `.gitignore` and `.gitattributes` added at `3c53b12`)  
**Scope:** Inspection of the V1.0.0 "Performance Engineer (Caliper)" repository before V2 restructuring.

---

## 1. Inventory

Measured from the repository working tree (excluding `.git` and the untracked `caliper-prompt-pack/`):

| Top-level location | Files | Total lines | Notes |
|---|---:|---:|---|
| `(root)` (V1 files) | 6 | 530 | `README.md`, `SKILL.md`, `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SOURCES-AND-INTEGRATION.md` (plus 2 T1 files: `.gitignore`, `.gitattributes`, 48 lines) |
| `Docs/` | 3 | 155 | `GITHUB-MOBILE-UPLOAD.md`, `IMPLEMENTATION-AND-VALIDATION-REPORT.md`, `performance-engineer-v1.0.0.zip.sha256.txt` |
| `adapters/` | 5 | 315 | `claude-code.md`, `codex.md`, `gemini-cli.md`, `opencode.md`, `portable-agents.md` |
| `assets/` | 1 | 0 | `caliper.jpeg` (binary) |
| `benchmarks/` | 6 | 341 | `benchmark-design.md`, `load-testing.md`, `performance-budgets.md`, `regression-detection.md`, `reporting.md`, `statistical-validity.md` |
| `core/` | 9 | 611 | `continuous-integration.md`, `continuous-monitoring.md`, `operating-principles.md`, `optimization-workflow.md`, `profiling-workflow.md`, `review-checklist.md`, `risk-classification.md`, `stack-detection.md`, `validation-rules.md` |
| `examples/` | 5 | 277 | `ai-inference-example.md`, `database-example.md`, `python-example.md`, `rust-example.md`, `web-example.md` |
| `languages/` | 8 | 507 | `cpp.md`, `csharp.md`, `go.md`, `java.md`, `javascript-typescript.md`, `other-languages.md`, `python.md`, `rust.md` |
| `patterns/` | 7 | 400 | `algorithmic-complexity.md`, `caching.md`, `data-processing.md`, `data-structures.md`, `database-optimization.md`, `memory-allocation.md`, `parallelism.md` |
| `profiling/` | 9 | 476 | `concurrency.md`, `cpu.md`, `database.md`, `gpu.md`, `io-network.md`, `memory.md`, `runtime-compiler.md`, `scalability.md`, `system-level.md` |
| `templates/` | 6 | 266 | `baseline.md`, `benchmark-results.md`, `optimization-proposal.md`, `performance-ledger.md`, `performance-report.md`, `regression-report.md` |
| `tests/` | 5 | 569 | `acceptance-criteria.md`, `scenario-tests.md`, `skill-validation.md`, `validate_package.py`, `validation-report.md` |
| **Total (V1)** | **70** | **4,447** | (72 files / 4,495 lines including T1 `.gitignore` and `.gitattributes`) |

---

## 2. Reuse Table

| V1 path | Decision | Reason | Owner stage |
|---|---|---|---|
| `LICENSE` | Keep as is (and copy to `skills/caliper/LICENSE`) | MIT license, valid and complete | P0 |
| `assets/caliper.jpeg` | Keep as is | Owner-supplied logo referenced by `README.md` | P0 |
| `README.md` | Keep and adapt (rewrite for V2) | Must reflect Caliper identity, `skills/caliper/` install flow, and honest V2 planned status | P0 (then P9/P10) |
| `CHANGELOG.md` | Keep and adapt | Preserve 1.0.0 history with identity note; add `[Unreleased]` | P0 (ongoing) |
| `CONTRIBUTING.md` | Keep and adapt | Update identity, layout, and document `scripts/check_identity.py` | P0 |
| `SOURCES-AND-INTEGRATION.md` | Keep as is | Records third-party research and licensing provenance | P0 (recheck links in P9) |
| `SKILL.md` | Keep and adapt | Move to `skills/caliper/SKILL.md`; rename to `caliper` in P0; integrate toolkit routing in P9 | P0, P9 |
| `core/` (9 files) | Keep and adapt | Strong methodology; move to `skills/caliper/core/`; align with toolkit CLI/safety in P9 | P0, P9 |
| `profiling/` (9 files) | Keep and adapt | Substantive profiler guides; move to `skills/caliper/profiling/`; align with P5 adapters in P9 | P0, P9 |
| `languages/` (8 files) | Keep and adapt | Useful language playbooks; move to `skills/caliper/languages/` | P0, P9 |
| `benchmarks/` (6 files) | Keep and adapt | Good concepts; `regression-detection.md` and `performance-budgets.md` must reconcile with P6 | P0, P6, P9 |
| `patterns/` (7 files) | Keep as is (relocated) | Vendor-neutral optimisation patterns; move to `skills/caliper/patterns/` | P0 |
| `adapters/` (5 files) | Keep and adapt | Rename paths/install instructions and mark `Status: Documented` in P0; re-verify + add Antigravity in P9 | P0, P9 |
| `templates/` (6 files) | Keep and adapt | Markdown skill templates move to `skills/caliper/templates/`; toolkit YAML/JSON templates added later at root `templates/` | P0, P6+ |
| `examples/` (5 files) | Keep as is (relocated) | Skill walkthrough examples move to `skills/caliper/examples/` | P0 |
| `tests/validate_package.py` | Keep and adapt | Move to `skills/caliper/tests/validate_package.py`; scope to skill folder and add LICENSE check | P0, P1 |
| `tests/skill-validation.md`, `scenario-tests.md`, `acceptance-criteria.md`, `validation-report.md` | Keep and adapt | Move to `skills/caliper/tests/`; archive V1 `validation-report.md` to `docs/history/v1/validation-report-v1.0.0.md` | P0, P9 |
| `Docs/GITHUB-MOBILE-UPLOAD.md`, `Docs/IMPLEMENTATION-AND-VALIDATION-REPORT.md`, `Docs/performance-engineer-v1.0.0.zip.sha256.txt` | Retire to history | V1 release artifacts; move to `docs/history/v1/` with historical banner | P0 |

---

## 3. Test and Coverage Audit

`tests/validate_package.py` (stdlib-only) runs **29 static checks**:

1. `required files and directories exist`
2. `all expected modules exist`
3. `no stub modules (< 25 lines)`
4. `no junk files or folders`
5. `GitHub-safe ASCII filenames`
6. `all text files are UTF-8`
7. `no local absolute paths in docs`
8. `no unfinished-work placeholder markers`
9. `SKILL.md has frontmatter with name and description`
10. `name is valid (lowercase, digits, hyphens, <= 64)`
11. `description is single-line and <= 1024 chars`
12. `compatibility (if present) <= 500 chars`
13. `SKILL.md under 500 lines`
14. `all relative links and anchors resolve`
15. `every Markdown file is reachable from SKILL.md or README.md`
16. `README references assets/caliper.jpeg`
17. `no long duplicated lines across files`
18. `README names the project (Caliper) and skill (Performance Engineer)`
19. `tier names GREEN/AMBER/RED defined in router and risk module`
20–29. `scenario A` through `scenario J`: required instructions present (static substring checks).

**What `validate_package.py` cannot prove:**
- Whether any coding agent actually discovers, loads, or follows `/caliper` (or V1 `/performance-engineer`) instructions.
- Whether agent-specific discovery paths and mention syntaxes in `adapters/*.md` work in live agent versions.
- Whether any measurement, profiling, or regression logic works (no Python toolkit code exists in V1).

**Baseline result measured:**
- In a clean unzipped V1 snapshot (per `tests/validation-report.md`): **28/29** passed; only `every Markdown file is reachable from SKILL.md or README.md` failed (`Docs/GITHUB-MOBILE-UPLOAD.md`, `Docs/IMPLEMENTATION-AND-VALIDATION-REPORT.md`).
- In this git clone (with `.git/` and untracked `Docs/caliper-prompt-pack/` present): **24/29** passed; additional failures were `.git/` flagged as junk and `caliper-prompt-pack/` files flagged for reachability/paths/placeholders/duplication.
- **No coding agent has ever been run against the V1 scenario tests (A–J).**

---

## 4. Dependencies and Licensing

- **Runtime dependencies:** None in V1 (Markdown-only skill + stdlib-only `validate_package.py`).
- **Root `LICENSE`:** Verified MIT License, `Copyright (c) 2026 Folajimi Olabode`.
- **`SOURCES-AND-INTEGRATION.md`:** Internally consistent on third-party provenance (states no third-party text or code is copied; four external skill repos are linked/adapted in original wording).
  - **Minor inconsistency flagged:** `SOURCES-AND-INTEGRATION.md` line 89 states the copyright holder text in `LICENSE` is `"Caliper contributors"`, whereas `LICENSE` line 3 actually says `Copyright (c) 2026 Folajimi Olabode`.
  - **Unverifiable claims:** The external repo commit hashes, dates, and agent documentation URLs checked on 2026-11-30 were not re-fetched here (out of scope for P0; agent docs re-verification is scheduled for P9).
- **Logo (`assets/caliper.jpeg`):** Hand-drawn, supplied and signed by the repository owner; requires no third-party attribution.

---

## 5. Old-Name Audit

Command run: `grep -rIn -i --exclude-dir=.git --exclude-dir=caliper-prompt-pack "performance-engineer\|performance engineer" .`

| File | Hit count | Classification | Action (T4 / T3) |
|---|---:|---|---|
| `SKILL.md` | 4 | Rename / rewrite (2: `name: performance-engineer`, H1); descriptive-prose-ok (2: "acting as a performance engineer", description) | Update `name: caliper` and H1 `# Caliper`; keep role prose |
| `README.md` | 10 | Rename / rewrite (9); descriptive-prose-ok (1: "work like a performance engineer") | Rewrite for Caliper identity and `skills/caliper/` install |
| `CONTRIBUTING.md` | 1 | Rename | Replace "Performance Engineer" with "Caliper" |
| `CHANGELOG.md` | 1 | Preserve-as-history | Keep 1.0.0 entry; add identity note + `[Unreleased]` |
| `SOURCES-AND-INTEGRATION.md` | 1 | Preserve-as-history | Historical research note ("Performance Engineer skill (project identifier: **Caliper**)") |
| `adapters/claude-code.md` | 8 | Rename / rewrite | Update paths/names to `caliper`, rewrite install, add `Status: Documented` |
| `adapters/codex.md` | 6 | Rename / rewrite | Update paths/names to `caliper`, rewrite install, add `Status: Documented` |
| `adapters/gemini-cli.md` | 4 | Rename / rewrite | Update paths/names to `caliper`, rewrite install, add `Status: Documented` |
| `adapters/opencode.md` | 10 | Rename / rewrite | Update paths/names to `caliper`, rewrite install, add `Status: Documented` |
| `adapters/portable-agents.md` | 6 | Rename / rewrite | Update paths/names to `caliper`, rewrite install, add `Status: Documented` |
| `tests/validate_package.py` | 4 | Rename / rewrite | Update docstrings, usage, and README terminology check |
| `tests/validation-report.md` | 3 | Replace (regenerate) + archive V1 | Archive V1 report to `docs/history/v1/`; regenerate for `skills/caliper` |
| `Docs/GITHUB-MOBILE-UPLOAD.md` | 9 | Preserve-as-history | Move to `docs/history/v1/` with historical banner |
| `Docs/IMPLEMENTATION-AND-VALIDATION-REPORT.md` | 6 | Preserve-as-history | Move to `docs/history/v1/` with historical banner |
| `Docs/performance-engineer-v1.0.0.zip.sha256.txt` | 1 | Preserve-as-history | Move to `docs/history/v1/` |

---

## 6. Assumptions Invalidated by V2

1. **Repo root as skill folder:** V1 assumes `git clone <repo> <skills>/performance-engineer` works because the repo root *is* the skill. V2 adds a Python toolkit (`src/`, `pyproject.toml`, `tests/`), so the skill must live in `skills/caliper/` and be installed by copying/symlinking that folder.
2. **Folder-name requirement:** `README.md` and `adapters/*.md` tell users the folder must be named `performance-engineer`. In V2 the skill name and folder are `caliper`.
3. **Unverified adapter invocation claims:** V1 adapters claim `/performance-engineer` (and `$performance-engineer` for Codex) as checked in Nov 2026 without live agent testing. V2 requires explicit `Documented` vs `Verified` status and P9 re-verification.
4. **`Docs/` capitalisation:** Capital `Docs/` collides with `docs/` on case-insensitive filesystems (Windows, macOS). Must be renamed to lowercase `docs/`.
5. **Static validator `.git` assumption:** `tests/validate_package.py` flags `.git` as a junk directory when run inside a real git clone, because V1 was validated against an exported ZIP. Scoping the validator to `skills/caliper/` resolves this.
6. **Documentation-only metrics/budgets:** V1 `benchmarks/regression-detection.md` and `benchmarks/performance-budgets.md` describe workflows without an underlying measurement engine. V2 requires toolkit-backed measurements and forbids documenting unimplemented CLI/config behavior.
