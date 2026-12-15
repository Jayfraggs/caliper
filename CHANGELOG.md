# Changelog

All notable changes to this project are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- Renamed skill and repository identity to **Caliper** (`skills/caliper/SKILL.md`, `README.md`, `CONTRIBUTING.md`, and `skills/caliper/adapters/*`).
- Restructured the repository so the V1 skill lives in `skills/caliper/` (with its own `LICENSE` copy) and V1 release docs are archived under `docs/history/v1/`.
- Updated adapter install instructions to the copy-the-folder flow (`skills/caliper` -> `<skills-location>/caliper`) and marked all adapters `Status: Documented`.

### Added

- `.gitignore` and `.gitattributes` (LF line endings for text/source/Markdown).
- V1.0.0 audit report (`docs/audits/v1-audit.md`) and V2 architecture/planning docs under `docs/`.
- Repository validation scripts `scripts/check_identity.py` and `scripts/check_repo_docs.py`.
- Python toolkit foundation (`caliper-perf` / `caliper` CLI): strict Pydantic config (`1.0`) + migration framework, atomic locked `JsonStorage`, `CommandRunner` execution service, `SafetyPolicy`, `environment` + `CapabilityRegistry`, `init` / `validate` / `doctor` / `--version` CLI, and GitHub Actions CI workflows.
- Project intelligence (`caliper inspect [--deep] [--save]`, `caliper integrations`): static, non-executing detectors for 8 ecosystems + generic fallback, monorepo workspace discovery, symlink/XML hardening, extended hardware/runtime/Git inspection, and detection-level capability probes.
- Benchmark core (P3): schema `1.0` benchmark/baseline models, pure stdlib statistics (withheld percentiles, Student-t & seeded bootstrap median CIs, Tukey/MAD outliers, drift & warmup flags), sampling-plan provenance, config `1.1` (`1.0 -> 1.1` migration), environment comparability, `BenchmarkStore`, immutable baselines with supersession, neutral informational comparison, and `caliper validate` recomputation/hash checks.

## [1.0.0] - 2026-11-30

First release of **Performance Engineer** (project identifier: Caliper).

*Note: Released under the name Performance Engineer; the product is now **Caliper**.*

### Added

- Master router [SKILL.md](skills/caliper/SKILL.md) with Agent Skills frontmatter, engagement rules, the 12-step loop, domain and language routing, guarded autonomy summary, evidence rules, and a module index.
- **Core** modules: operating principles with an evidence ladder; stack detection and tool inventory; profiling workflow; optimization workflow; validation rules with a rejection protocol; GREEN/AMBER/RED risk classification with an approval request format; continuous monitoring; continuous integration guidance; review checklist.
- **Profiling** modules for CPU, memory, GPU and accelerators, I/O and network, concurrency, database, system-level (including mobile, desktop, embedded), runtime and compiler, and scalability.
- **Language** modules for Python, Rust, JavaScript and TypeScript, C and C++, Java, Go, and C#, plus a generic fallback workflow for other languages.
- **Benchmark** modules: benchmark design, statistical validity, regression detection, performance budgets (derived from measured variance, no universal thresholds), load testing (including coordinated omission), and reporting.
- **Pattern** modules: algorithmic complexity, data structures and layout, memory and allocation, caching, parallelism, database optimization, data processing and serialization.
- **Adapters** for Claude Code, OpenCode, OpenAI Codex, and Gemini CLI, plus a portable guide for any Markdown-based agent, with native, configured, and unavailable features distinguished and no invented configuration schemas.
- **Templates**: baseline, benchmark results, optimization proposal, performance report, regression report, and performance ledger.
- **Examples**: Python (with measured results from an actual run), Rust, web, database (approval flow), and AI inference. Examples other than Python are structure demonstrations with placeholders for measurements.
- **Tests**: ten scenario tests with a test matrix, acceptance criteria and agent-run rubric, a skill-validation guide, a validation report, and `validate_package.py`, a standard-library static validator.
- Project documentation: README with the Caliper logo, CONTRIBUTING, SOURCES-AND-INTEGRATION (research on four reference repositories and licence review), and an MIT LICENSE.

### Known limitations

- No real coding-agent integration tests were run for this release; scenario results are NOT RUN. Only static package validation was performed.
- Agent adapter details were verified against official documentation at authoring time and may change; each adapter says how to re-verify.
- Hook configurations and plugin manifests are intentionally not shipped.
- Non-Python examples contain placeholders instead of measurements.
