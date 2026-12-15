> **Historical document (V1.0.0).** Written before the project was renamed to Caliper. Old names and install instructions are preserved here as a record and are not current.

# Implementation and Validation Report: Performance Engineer (Caliper) v1.0.0

Date: 2026-11-30. This file is delivered next to the ZIP, not inside it (it contains the ZIP's checksum, which cannot be embedded in the archive it describes).

## 1. What was built

A portable, guarded-autonomy performance engineering skill: a router `SKILL.md`; 9 core, 9 profiling, 8 language, 6 benchmark, and 7 pattern modules; 5 agent adapters; 6 templates; 5 examples; scenario tests, acceptance criteria, validation docs, and a static validator; plus README (with the supplied caliper logo), CONTRIBUTING, CHANGELOG, SOURCES-AND-INTEGRATION, and an MIT LICENSE. 67 files, about 40,000 words, 864 KB unpacked.

Architecture changes from the proposed layout, with reasons:

| Change | Reason |
|---|---|
| Added `core/stack-detection.md` | The brief requires detecting the stack and loading only relevant modules |
| Added `profiling/runtime-compiler.md` and `profiling/scalability.md` | Two of the eight required domains had no home in the proposed tree |
| Replaced `patterns/serialization.md` with `patterns/data-processing.md` | The data-processing domain needed a home; serialization is a section of it |
| Added `templates/performance-ledger.md` | A log of kept, reverted, and inconclusive attempts prevents retrying dead ideas |
| Added `tests/validation-report.md` and `tests/validate_package.py` | Distinguish static validation from agent testing; make validation repeatable |
| Added `assets/caliper.jpeg` | The logo you supplied, used at the top of the README |

## 2. Research (Phase 1)

All four repositories were cloned and inspected on 2026-11-30; details, licences, and decisions are in `SOURCES-AND-INTEGRATION.md`. Key findings:

- **Osmani agent-skills (MIT):** verified `performance-optimization` skill and checklists; concepts adapted in original wording; fixed numeric budgets not adopted.
- **Intel skills (Apache-2.0):** verified. It contains copies of the MIT performance skills plus Intel GPU (XPU) skills. **No general-purpose Python profiling or acceleration skill was found** (only `dpnp`, Intel-hardware-specific). Linked, not copied.
- **Intel performance skills (MIT, notice in `COPYRIGHT.md`):** verified `linux-perf`, `performance-patterns`, `phoronix-test-suite`; x86 Linux and C/C++ focus; linked.
- **Vercel agent-skills:** the README says MIT, but **no licence file or copyright line was found at the repository root**; provider-specific. Concepts adapted, nothing copied.
- Agent skill locations and activation were checked against official documentation for Claude Code, OpenCode, Codex, and Gemini CLI, and the Agent Skills specification.
- **No third-party text was copied**, so MIT applies to all text in the package.

## 3. Validation results

| Level | Result |
|---|---|
| Static validator (`tests/validate_package.py`) | **30 of 30 checks passed** (run on the build folder and again on the extracted ZIP). The first run reported 28 of 30; the two issues were fixed and re-run |
| Link and anchor check | Pass; every Markdown file reachable from SKILL.md or README.md |
| Contradiction review (tiers across modules) | Manual grep review; one inconsistency (production profiling tier) fixed |
| Python example | Actually executed: 3,006 differential cases, 0 mismatches; timings measured (noisy single-vCPU sandbox) |
| **Agent integration tests (10 scenarios)** | **NOT RUN.** No coding agent was installed or run. Scenario "PASS" in the matrix means only that the required instructions exist |
| Rust, web, database, AI inference examples | Not executed; they use placeholders for measurements and say so |

## 4. Packaging verification

| Check | Result |
|---|---|
| ZIP name | `performance-engineer-v1.0.0.zip`, 559,320 bytes |
| Top-level directories | Exactly one: `performance-engineer/` (78 entries: 67 files and 11 directories) |
| Junk files (`__pycache__`, `.DS_Store`, `node_modules`, `.git`, `.pyc`) | None |
| Absolute or `..` paths inside the archive | None |
| Archive integrity | `testzip` returned no errors |
| Extraction into a clean directory | Succeeded; `diff -r` against the unpacked source folder: **identical** |
| Source folder vs ZIP contents | Identical |
| Logo | `assets/caliper.jpeg` byte-identical to your upload |
| SHA-256 | `8a18f4ca870f5870d1e267abaa2389be95c2459762d3a9172ad4619a12e41904` (also in `performance-engineer-v1.0.0.zip.sha256.txt`; `sha256sum -c` returned OK) |

## 5. Limitations and open items

1. Agent behavior is unproven (see section 3). Plan to run the scenarios in `tests/scenario-tests.md` once the skill is installed.
2. Adapters were checked against documentation text, not by installing each agent. Hook and plugin configurations are intentionally not shipped; the adapters tell you where to verify them.
3. The Android upload guide was not tested on a device. GitHub's mobile uploader may not accept folders, so the guide leads with a Termux and Git method and a browser-only fallback.
4. The LICENSE copyright holder reads "Caliper contributors"; change it to your name if you prefer.
5. The logo's licence status is yours to confirm; the README states it was supplied by the repository owner. If the image was generated with an AI tool, check that tool's terms before releasing it under MIT.
6. The folder must be named `performance-engineer` when installed into an agent (the Agent Skills rule that the folder matches the skill name), even if your GitHub repository has another name.
