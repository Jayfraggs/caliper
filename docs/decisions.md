# Pinned decisions

Two kinds. **PINNED** came from the V2 spec or from the earlier build's verified findings; do not change without asking the user. **PROPOSED** are the pack author's recommendations where the spec is silent or where a layout problem needed solving. The user may edit these before starting; otherwise follow them. In P0, copy this file to `docs/decisions.md` in the repo and keep it current: any new decision you make goes there with a one-line reason.

Confidence labels are the pack author's, not the agent's.

## PINNED: from the spec

- **D-00 Identity, stack, scope.** Names, Python 3.11+, Typer + Pydantic v2 + PyYAML, JSON/JSONL storage with optional SQLite, guarded autonomy, local-first, the non-goals list. See `reference/SPEC-DIGEST.md`.

## PINNED: from the earlier (lost) build's verified design

These survive only as text, so they are the only memory of what was learned. Confidence: high that they were verified at the time; medium that every detail was recorded.

- **D-10 Measurement semantics.**
  - Raw samples are authoritative. Statistics are pure functions of them and must be recomputable (`validate` recomputes and compares).
  - Percentiles are **withheld** below `1/(1-p)` samples: p90 needs 10, p95 needs 20, p99 needs 100.
  - Confidence intervals need n >= 10: t-interval for the mean, **seeded** bootstrap for the median (seed recorded), none above 5000 samples.
  - Outliers are reported, never removed.
  - A coverage simulation test shows the intervals hit roughly their nominal level (the earlier build measured 94.8% for the t-interval and 94.3% for the bootstrap median interval at nominal 95%). Re-do the study; do not assume the numbers.
- **D-11 Run statuses.** `completed` (the only valid measurement), `failed`, `timed_out`, `interrupted`, `insufficient_samples`, `correctness_failed`. Only `completed` runs can become baselines. The correctness command runs **before** measurement and blocks it.
- **D-12 Baselines are immutable.** A replacement is a new record with a `supersedes` link and needs an explicit `--replace`. Nothing is overwritten or deleted.
- **D-13 Adapter boundary.** Benchmark adapters never run processes and never persist anything. Everything goes through `CommandRunner` and `JsonStorage`. Category support is reported as `native` vs `custom`.
- **D-14 No regression verdicts before P6.** P3/P4 offer an *informational* comparison only (differences, sample counts, environment comparability, no PASS/FAIL language).
- **D-15 Framework settings mapping.** Frameworks do their own sampling, so each adapter declares how Caliper's settings map: pytest-benchmark = minimum rounds; pyperf = exact (`processes x values`); Criterion = sample size (minimum 10) with **time-based** warmup; benchmark.js = minimum samples, no warmup control; generic = Caliper repeats the command itself.
- **D-16 Config evolution.** Schema `1.0` at P1; `1.1` at P3 (adds `benchmarking` and related keys) with a registered migration. Benchmark definitions and benchmark records carry their own schema `1.0`. Until the first tagged alpha you may amend the in-development version without a new bump; after that, every config change is a new minor version plus a tested migration, with backup before migrating.

## PROPOSED: where the pack author decided

- **D-01 Skill location: `skills/caliper/`, not `skill/`.** *Why:* the Agent Skills convention expects the skill folder name to equal the frontmatter `name`; `skill/` would install as "skill". `skills/caliper/` can be copied or symlinked whole into any agent's skills directory. *Cost:* `git clone <repo> <skills>/caliper` no longer works; install becomes "copy one folder", which P9 documents per OS. *Also:* the whole V1 tree (including its `tests/` and validator) moves into `skills/caliper/`, so the skill folder stays self-contained and its relative links keep working. Root `tests/` becomes the pytest suite. Confidence: medium-high; the earlier build's notes about excluding `skills/` from ruff suggest it used this path too.
- **D-02 `docs/` is lowercase.** V1's `Docs/` moves to `docs/history/v1/` with a "historical, pre-Caliper names preserved" banner on each file. Rename in two `git mv` steps so it works on case-insensitive filesystems.
- **D-03 Validator stays stdlib-only** and moves with the skill. A root pytest test runs it as a subprocess. Repo-level docs get their own checks.
- **D-04 Versions and tags.** Development versions are PEP 440: `2.0.0a1` after P4 (spec "Alpha"), `2.0.0b1` after P8 ("Beta"), `2.0.0rc1` after P9, `2.0.0` only after P10's gate table is honest. The agent may prepare tags and changelog but **must not push or tag**; the user does.
- **D-05 Distribution name.** `caliper` is taken on PyPI (known from the earlier build, not re-checked). Provisional: distribution `caliper-perf`, import package `caliper`, CLI `caliper`. Check availability with `https://pypi.org/pypi/<name>/json` (a 404 means free) at P1 and again at P10. A clash between our `caliper` import package and the existing PyPI project's import name is possible; document it in `docs/installation.md`.
- **D-06 Exit codes.** Spec codes 0 to 7 as written. Additions: **8 = a required tool or integration is unavailable** (distinct from a failed run, as the spec demands); **9 = another Caliper run holds the run lock**. The earlier build documented a code 9 but its meaning was not preserved, so this is a recreation, not a recovery. Mapping: `failed`, `timed_out`, `interrupted` -> 3; `correctness_failed` -> 5; `insufficient_samples` -> 6; safety block -> 7. One registry module; a test fails if any code is undocumented in `docs/cli-reference.md`.
- **D-07 `inspect` is read-only.** It writes nothing. `init` and `inspect --save` persist `.caliper/project.json`.
- **D-08 Config keys ship with behavior.** See the ownership list in `reference/SPEC-DIGEST.md` §8. No dead keys.
- **D-09 Go (`go test -bench`), JMH and Google Benchmark adapters are deferred.** They appear in the spec's engine description but not in its Phase 3 task list. They are registered as "documented, not implemented" in the capability registry and covered by the extension guide. Optional stretch in P10 if time remains.
- **D-17 Extra agent target: Google Antigravity** (the user's own agent). It is not in the spec. P9 adds it as a **Documented** adapter and gives the user a checklist to verify it. The user can approve or cancel this by editing this line.
- **D-18 Commit policy.** One branch per stage (`v2/p0` ... `v2/p10`), small commits per task, **local only**. No push, no tag, no force operations, no history rewriting. After each stage, produce a clean archive with `git archive` so a lost workspace costs one stage at most.
- **D-19 Regression policy semantics (decided in P6, recommended here).** `default_policy` values: `warning` (verdicts reported, exit code 0 unless BLOCKED), `fail` (FAIL -> 4), `strict` (FAIL -> 4, INCONCLUSIVE -> 6). **With no budget configured a comparison can reach at most WARNING**, never FAIL, because Caliper has no principled universal threshold (spec: no arbitrary universal thresholds).
- **D-20 Budgets live in `.caliper/budgets.yaml`**, following the spec's `performance_budgets:` list shape; a template ships in `templates/performance-budget.yaml`.
- **D-21 Retention is never automatic.** The retention config only *proposes*; deletion happens through an explicit `caliper history prune` that supports `--dry-run`, never touches baselines or experiments, and passes the safety policy.
- **D-22 Structure additions beyond the spec tree**, recorded as ADRs: an `execution/` package for `CommandRunner` (the spec requires one central service but gives it no folder); a `.caliper/backups/` directory for pre-migration backups; `scripts/` for repo tooling.
- **D-23 `auto_revert_failed_changes` is accepted only as `false`.** Auto-reverting edits project files, which the spec's own safety model forbids without approval. Validation rejects `true` with a clear message.
- **D-24 Platform claims.** Windows and macOS are "designed for, unverified" until a CI run on those operating systems is green **and the user reports it**. The agent's own machine is probably Linux; it must say so.

## Added during P0

- **D-25 Prompt pack location.** The user-extracted prompt pack is kept at `docs/caliper-prompt-pack/` and excluded from git via `.git/info/exclude` (instead of `build-pack/`) to match the user's request to unzip it into `docs/` while keeping commits clean.
- **D-26 Repo doc and identity scripts exclude `docs/caliper-prompt-pack/`.** Because the prompt pack is an untracked local build aid, `scripts/check_repo_docs.py` and `scripts/check_identity.py` skip `docs/caliper-prompt-pack/`.
- **D-27 Layering refinement (P1/P2).** Refined `docs/architecture.md` layering to L0–L9 (`safety`/`integrations` at L2 above `config`/`storage` at L1; `detection` at L5 above `environment` at L4) with zero same-layer cross-package imports.
- **D-28 Config shape decision (FX2 T5).** Keep shipped keys (`safety.default_timeout_seconds`, `safety.max_parallel_benchmarks`) instead of adding duplicate `execution.*` or `safety.max_parallel_processes` keys. See `docs/configuration.md` for the mapping table.

## Proof Pack Decisions (D-50 to D-67, copied from `caliper-proof-pack/DECISIONS-PROOF.md`)

- **D-50 CI is the only authority for non-Linux platforms (PINNED).** Windows, macOS and other platforms are verified only by GitHub-hosted runner results. No claim from local Linux runs.
- **D-51 Black-box first (PINNED).** The proof suite drives the installed CLI and inspects JSON and files. This keeps it valid against both the "before" and "after" product versions.
- **D-52 One suite, two products (PINNED).** The BEFORE dataset and the AFTER datasets are produced by the **same suite commit** against two product commits. The gate rejects a before/after pair with different suite SHAs. If the suite must change after the BEFORE run (a test bug), BEFORE is re-run with the corrected suite on the same product commit.
- **D-53 No silent skips (PINNED).** Statuses are `pass`, `fail`, `error`, `expected-unsupported` (actively asserted), `not-implemented` (docs say so), `skipped` (blocks publication unless allow-listed), `not-applicable` (declared scope).
- **D-54 Assertions on classes and large effects (PINNED).** Real-timing assertions use effects of 3x or more with documented tolerances, and verdict classes (never FAIL on unchanged code, always detects a large slowdown). Precise rates (false alarm, detection) are measured over many trials and judged against pre-registered criteria, never asserted from one run.
- **D-55 Pre-registration (PINNED).** Statistical pass criteria are written and committed (`proof/stat-criteria.yaml`) **before** the first statistical run, and changed only with a written justification and a re-run.
- **D-56 Retries and repetition (PROPOSED).** At most one automatic retry for timing-sensitive end-to-end cells; every retry is recorded. Publication requires **K = 3 consecutive complete matrix runs** on the identical product and suite SHAs with zero failures; a cell that passed only after retry in any of the K runs is shown as flaky and blocks publication until fixed.
- **D-57 Publication gate (PINNED).** `proof/gate.py` enforces the publication rules. A failing gate prints exactly what is missing. Nothing deploys without a pass.
- **D-58 Publication path (PINNED).** The site is built only from committed, hash-verified datasets by a generator, deployed only by the gated workflow, triggered manually, behind the `github-pages` environment (recommended: a required reviewer). A **preview** mode builds the site as an artifact, watermarked "PREVIEW: gate not passed", and never deploys.
- **D-59 Show what is not proven (PINNED).** The site lists everything outside CI's reach (agent adapters in real agents, GPU, production use) and every allow-listed skip, `expected-unsupported` and `not-implemented` item.
- **D-60 Redaction (PINNED).** Evidence excerpts and datasets are scrubbed of runner user names, home and workspace paths, tokens, environment values and emails; a scan runs on every dataset and on the generated site.
- **D-61 Dev-only tooling (PROPOSED).** `hypothesis`, `pytest-timeout` and similar are allowed in the proof environment only.
- **D-62 Canaries are informational (PROPOSED).** Latest-version and latest-image canaries are displayed with their date and never block publication; the pinned matrix is what the gate judges.
- **D-63 Documentation claims require proof (PINNED).** Anything documented as a working command, option, key, exit code or adapter must be covered by a proof test; undocumented-as-implemented features are `not-implemented`. A new documented feature without a test blocks publication.
- **D-64 Sabotage never touches the product (PINNED).** Defect-injection runs on a temporary copy in CI. The sabotage definitions live under `proof/sabotage/` and are never applied to the committed product.
- **D-65 Corpus projects are pinned and not vendored (PINNED).** Fetch at a recorded commit SHA at test time, check the license, modify nothing.
- **D-66 Showcase numbers are verbatim (PINNED).** Values on the site come from Caliper's own JSON output captured in CI; the generator never recomputes, rounds beyond display, or hand-edits them.
- **D-67 Published scope (PROPOSED).** The first publication covers the stabilised 2.0 product. Later waves add requirements and tests with the feature; each republication re-runs the gate. Before/after is shown for the stabilisation; later waves show an additional AFTER run.
- **D-68 Proof pack location (X0).** The extracted proof pack lives at `docs/caliper-proof-pack/` and is excluded via `.git/info/exclude` (matching D-25); `docs/caliper-proof-pack/` and `docs/caliper-v2x-pack/` remain untracked local build aids.

