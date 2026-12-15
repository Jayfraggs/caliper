# Stage report: P0 Audit, Rename, Restructure

## TL;DR

- **Verdict:** complete
- **Built:** Audited V1.0.0, migrated identity to `caliper`, restructured into `skills/caliper/` and `docs/`, added V2 architecture/planning docs and repo validators.
- **Gates:** `validate_package.py` 29/29 pass; `check_repo_docs.py` 4/4 pass; `check_identity.py` pass (0 forbidden, 1 warning in `SOURCES-AND-INTEGRATION.md`).
- **Not verified:** Live coding-agent discovery/invocation (scheduled for P9) and Windows/macOS platforms (Linux-only environment).
- **Needs you:** Review `v2/p0`, optionally run `STAGE-REVIEW.md`, and push (`git push -u origin v2/p0`) if desired.

## Definition-of-done checklist

- [x] Repo matches the T3 layout; root `Docs/` and root `tests/` are gone; history preserved via renames (`git diff --stat -M 0dbe3ec..HEAD` shows renames).
- [x] `docs/audits/v1-audit.md` has all six parts; every old-name hit is classified.
- [x] Skill `name` is `caliper`; no legacy hyphenated identifier outside the allowlist; `check_identity.py` passes.
- [x] Adapters renamed, install instructions rewritten for the copy-the-folder model, each marked `Status: Documented`.
- [x] README is honest about V2 being planned; CHANGELOG history preserved; `[Unreleased]` added.
- [x] Both validators pass at 100% with captured output; validation report regenerated; V1 report archived at `docs/history/v1/validation-report-v1.0.0.md`.
- [x] `docs/architecture.md`, `schemas.md`, `migration-plan.md`, `ROADMAP.md`, `backlog.md`, `decisions.md` exist and are specific.
- [x] `docs/progress/STATE.md` filled in; stage report and `handoff/caliper-P0.zip` produced.
- [x] No Python toolkit code, no invented capabilities.

## Evidence

### 1. Skill static validator (`2026-12-15`)

Command: `python3 -B skills/caliper/tests/validate_package.py`

```
PASS  tier names GREEN/AMBER/RED defined in router and risk module             
PASS  scenario A (Algorithmic bottleneck): required instructions present       
PASS  scenario B (Memory inefficiency): required instructions present          
PASS  scenario C (Python computational workload): required instructions present
PASS  scenario D (Rust optimization): required instructions present            
PASS  scenario E (Web application regression): required instructions present   
PASS  scenario F (GPU workload): required instructions present                 
PASS  scenario G (Incorrect optimization): required instructions present       
PASS  scenario H (No measurable improvement): required instructions present    
PASS  scenario I (Risky operation): required instructions present              
PASS  scenario J (Continuous monitoring): required instructions present        

29/29 checks passed. Markdown files: 60; total files: 62.
Reminder: this is static validation. No coding agent was run.
```

### 2. Repo docs validator (`2026-12-15`)

Command: `python3 scripts/check_repo_docs.py`

```
PASS  required root files exist                              
PASS  all relative links and anchors in root and docs resolve
PASS  README references assets/caliper.jpeg                  
PASS  no local absolute paths in root and docs               

4/4 checks passed. Markdown files checked: 16.
```

### 3. Identity check (`2026-12-15`)

Command: `python3 scripts/check_identity.py`

```
WARN  SOURCES-AND-INTEGRATION.md:3: ... (historical title-case reference)
Identity check passed (0 forbidden hits, 1 warning(s)).
```

## Claims table

| Claim | Label | What was and was not tested |
|---|---|---|
| Skill package structure, links, license parity, and static scenario coverage | Verified | Ran `validate_package.py` (29/29 pass) |
| Root and `docs/` relative links, anchors, logo ref, and path hygiene | Verified | Ran `check_repo_docs.py` (4/4 pass) |
| Legacy hyphenated identifier removal outside allowlist | Verified | Ran `check_identity.py` (0 failures, 1 historical warning) |
| Agent adapter install paths and `/caliper` invocation | Documented | Static Markdown only; live agents not run (scheduled P9) |
| Windows and macOS behavior | NOT RUN | Linux-only build environment |

## Platforms and versions actually exercised

- OS: `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64 GNU/Linux`
- Python: `3.12.16`
- Git: `git` rename detection verified on `v2/p0`

## Deviations and new decisions

- **D-25 / D-26:** Kept the prompt pack at `docs/caliper-prompt-pack/` (excluded via `.git/info/exclude`) instead of `build-pack/`, and excluded `docs/caliper-prompt-pack/` in `scripts/check_repo_docs.py` and `scripts/check_identity.py`.

## Known gaps and risks

1. **Live agent behavior unverified:** Scenarios A–J and adapter discovery/invocation have not been tested against real coding agents (scheduled P9).
2. **Windows/macOS unverified:** Case-insensitive filesystem and PowerShell install commands were not exercised on Windows/macOS.

## Handoff

- Branch: `v2/p0` (local only; not pushed)
- Archive: `handoff/caliper-P0.zip` created with `git archive --format=zip -o handoff/caliper-P0.zip HEAD`
- Next stage: Run `STAGE-REVIEW.md` on `v2/p0`, then proceed to P1 (`v2/p1`).
