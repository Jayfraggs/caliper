# Sources and Integration Decisions

This document records what was investigated before building the Performance Engineer skill (project identifier: **Caliper**), what each source offers, its licence, and what was adopted, adapted, linked, or excluded. The goal is a single, coherent skill, not a bundle of overlapping third-party instructions.

## Summary of decisions

- **No third-party text, code, or files are copied into this repository.** Ideas from the sources were understood and rewritten in original wording and structure. Because nothing is copied, no third-party licence notices are required in this package; the credits below are given as good practice.
- The original material in this repository is licensed under MIT ([LICENSE](LICENSE)).
- Where a source's material would be valuable but is specific to one platform (Intel hardware, Vercel hosting), this skill **links** to it as an optional companion rather than duplicating it.

## How the research was done

On 2026-11-30 each repository was cloned (shallow) and inspected: top-level structure, licence files, the skills with performance relevance, and their supporting files. Only the performance-relevant skill files were read in full; other files were listed, not reviewed. Statements below about what a repository contains come from that inspection. Agent integration details were checked against the official documentation pages listed at the end. Repositories and documentation change; verify before relying on any detail.

## A. Addy Osmani - Agent Skills

- URL: https://github.com/addyosmani/agent-skills
- Inspected: commit `e997ac5`, dated 2026-11-23.
- Licence: MIT, `Copyright (c) 2025 Addy Osmani` (file `LICENSE`).
- Structure: `skills/` (about 25 skills), `references/`, `agents/`, `commands/`, `hooks/`, `docs/` (per-agent setup guides including OpenCode, Codex, and Gemini CLI), `evals/`.
- Verified relevant material: `skills/performance-optimization/SKILL.md` (with `references/`), `references/performance-checklist.md`, `agents/web-performance-auditor.md`, `commands/webperf.toml`; related skills for observability and browser testing with developer tools.

| Aspect | Assessment |
|---|---|
| Strengths | A clear measure, identify, fix, verify, guard loop; a strict keep-or-revert decision table; an attempts ledger so dead ideas are not retried; symptom-driven "where to start measuring" routing; common-rationalization and red-flag lists; guidance on pairing synthetic and field measurement |
| Weaknesses for our scope | Centered on web, JavaScript, and backend query work; little on native code, memory profilers, concurrency analysis, GPUs, or numerical correctness; includes fixed numeric budgets (for example bundle size and latency figures), which conflicts with our rule against universal thresholds |
| Portability | Skills are Markdown and portable; some hooks and commands are agent-specific |
| Decision | **Adapt concepts, write original text.** Adopted ideas: "a neutral result is a revert" ([core/operating-principles](skills/caliper/core/operating-principles.md)); an append-only attempt ledger ([templates/performance-ledger](skills/caliper/templates/performance-ledger.md)); symptom-to-measurement routing ([SKILL.md](skills/caliper/SKILL.md), [core/profiling-workflow](skills/caliper/core/profiling-workflow.md)); a verification checklist ([core/review-checklist](skills/caliper/core/review-checklist.md)). **Not adopted:** fixed budget numbers (replaced by measured budgets, [benchmarks/performance-budgets](skills/caliper/benchmarks/performance-budgets.md)); web-only framing. |

## B. Intel - Skills

- URL: https://github.com/intel/skills
- Inspected: commit `a24b1d1`, dated 2026-11-25.
- Licence: Apache-2.0 (`LICENSE`), with a `NOTICE` file stating that some skills are copies of skills maintained in other repositories and listing their upstreams and licences. Each copied skill directory carries a `.source.json`.
- Structure: about 35 skills under `skills/`, plus tooling, schemas, and templates.
- What it contains that relates to performance:
  - `linux-perf`, `performance-patterns`, `phoronix-test-suite`: copies from the repository in section C (MIT upstream, per `NOTICE` and `.source.json`).
  - Intel GPU (XPU) profiling and deployment skills such as `torch-xpu-profile`, `xpu-profile-unitrace`, `vllm-xpu-profile` (the NOTICE attributes the XPU skills to `intel/gpu-ai-skills`, Apache-2.0).
  - `onetbb-quickstart` (C++ parallelism with oneTBB) and a family of `dpnp-*` skills (NumPy-like arrays on Intel CPUs and GPUs).
- What the research request expected but was **not found**: a general-purpose Python profiling or acceleration skill. The Python-related material is `dpnp`, which targets Intel hardware. A search of the skills for common Python profilers and accelerators found none in dedicated skills.

| Aspect | Assessment |
|---|---|
| Strengths | Deep, hardware-aware CPU material (SIMD, cache behavior, false sharing) inherited from section C; XPU profiling workflows for Intel GPUs; careful provenance tracking of copied skills |
| Weaknesses for our scope | Vendor- and hardware-specific (x86 Linux, Intel XPU); mixed licences (Apache-2.0 repository containing MIT-originated copies); not a universal workflow |
| Portability | Skills are Markdown with helper scripts; hardware-specific by design |
| Decision | **Link, do not copy.** [profiling/cpu](skills/caliper/profiling/cpu.md) and [profiling/gpu](skills/caliper/profiling/gpu.md) cover the vendor-neutral workflows in original wording and point to Intel's skills as optional deep dives for x86 Linux and Intel XPU work. Copying would also bring Apache-2.0 notice obligations that are unnecessary for our goals. |

## C. Intel - Performance Skills

- URL: https://github.com/intel/intel-performance-skills
- Inspected: commit `3e33aec`, dated 2026-09-28.
- Licence: MIT, `Copyright (c) 2026 Intel Corporation`, stated in `COPYRIGHT.md` (the repository has no separate `LICENSE` file; the MIT text is in `COPYRIGHT.md`).
- Structure: three skills under `skills/` plus contribution files.
- Verified skills:
  - `linux-perf`: workflows for `perf stat` (IPC, cache and branch misses), `perf record` and `perf report` hotspots, `perf c2c` for false sharing, dual-profile core-count scaling, and structured hotspot reports; helper scripts for branch-probability analysis.
  - `performance-patterns`: a catalog of x86 C/C++ patterns with detection signals and fix playbooks (for example serial accumulators, TTAS spinlocks, SIMD upconversion, false sharing, per-CPU statistics, missing `restrict` or `vzeroupper`, condition-variable thundering herd, mutex to read-write lock, CPU dispatch, fast CRC32C, SIMD sort).
  - `phoronix-test-suite`: installing, running, and optimizing Phoronix Test Suite benchmarks.

| Aspect | Assessment |
|---|---|
| Strengths | Concrete, evidence-driven CPU workflows; a trigger-based loading design (load only what the context needs); strong treatment of hardware counters and contention |
| Weaknesses for our scope | x86 and Linux and C/C++ focus; Phoronix benchmark orchestration is out of scope; not language-neutral |
| Portability | Portable Markdown, narrow platform |
| Decision | **Link, adapt the general ideas in original wording.** Adopted: counters-then-sampling-then-annotate sequence and the reading of IPC, cache-miss, and branch-miss signals ([profiling/cpu](skills/caliper/profiling/cpu.md)); the idea of loading detailed pattern files only when a trigger matches ([SKILL.md](skills/caliper/SKILL.md) routing). Excluded: x86-specific playbooks, Phoronix tooling. Users doing x86 SIMD work are pointed to this repository for depth. To avoid duplicating Intel's instructions, no perf command recipes are reproduced beyond the tool descriptions needed for orientation. |

## D. Vercel Labs - Agent Skills

- URL: https://github.com/vercel-labs/agent-skills
- Inspected: commit `5a37a63`, dated 2026-11-20.
- Licence: the README states "MIT", and several `SKILL.md` files carry `license: MIT` in their frontmatter. **No `LICENSE` file or copyright line was found at the repository root.** Licence attribution is therefore less explicit than in the other repositories, which is one more reason not to reuse their text.
- Structure: `skills/` (composition patterns, deployment, React and React Native guidance, view transitions, web design guidelines, writing guidelines, and a Vercel optimization skill), `packages/`, `scripts/`.
- Verified relevant skills:
  - `react-best-practices`: React and Next.js performance rules (the skill states 70 rules in 8 categories, prioritized by impact: waterfalls, bundle size, server-side performance, client data fetching, re-renders, rendering, JavaScript, advanced patterns).
  - `react-native-skills`: React Native and Expo performance practices.
  - `vercel-optimize`: an observability-first audit for Vercel-hosted projects that collects metrics first and investigates only metric-backed candidates through deterministic gates.

| Aspect | Assessment |
|---|---|
| Strengths | Impact-ordered rule categories for frontend performance; the "evidence before investigation" doctrine (do not read source until a metric points at it); candidate-bound scope that prevents wandering code reviews |
| Weaknesses for our scope | Framework- and provider-specific (React, Next.js, Vercel); the optimization skill depends on Vercel metrics; licence notice not at repository root |
| Portability | Framework rules are portable to React projects; the Vercel skill is provider-specific |
| Decision | **Link and adapt the doctrine; keep provider-specific functionality optional and excluded.** Adopted ideas: evidence before investigation and bounded investigation scope ([core/profiling-workflow](skills/caliper/core/profiling-workflow.md), [core/stack-detection](skills/caliper/core/stack-detection.md)); impact-ordered thinking for frontend work ([languages/javascript-typescript](skills/caliper/languages/javascript-typescript.md)). Excluded: Vercel-specific deployment, metrics collection, and the React rule text. Teams on React or Vercel are pointed to these skills as optional companions. |

## Licence conclusion

| Item | Conclusion |
|---|---|
| Original material in this repository | MIT ([LICENSE](LICENSE)); copyright holder text is "Caliper contributors" and may be changed by the repository owner |
| Third-party material copied | None |
| Third-party material linked | The four repositories above, optional companions only |
| Compatibility risk | None identified, because nothing is copied. If a future contributor copies any third-party text, they must preserve the upstream copyright and licence notice and record it here; if compatibility cannot be established, link instead ([CONTRIBUTING](CONTRIBUTING.md)) |
| Logo image | `assets/caliper.jpeg` was supplied by the repository owner for this project; the owner should confirm they are comfortable releasing it under the repository licence, or replace it |

## Agent and format documentation consulted

Checked during research (November 2026); recheck before relying on exact paths or commands:

- Agent Skills specification: https://agentskills.io/specification (frontmatter fields, name rules, size guidance).
- Claude Code skills: https://code.claude.com/docs/en/skills (personal, project, and plugin locations; invocation).
- OpenCode agent skills: https://opencode.ai/docs/skills (discovery locations, `skill` tool, permissions).
- OpenAI Codex skills: https://developers.openai.com/codex/skills (repository and user scopes, `AGENTS.md` pairing).
- Gemini CLI Agent Skills: the Agent Skills page under the CLI docs in the `google-gemini/gemini-cli` repository (discovery tiers, activation and consent, management commands).

## What was not investigated

Other skill collections, vendor profiler manuals, and the full contents of every file in the four repositories were not reviewed. Exact hook names and configuration schemas for each agent were deliberately **not** copied into the adapters; the adapters direct readers to the official documentation instead.
