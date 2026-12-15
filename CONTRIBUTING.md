# Contributing to Caliper

Thank you for improving Caliper. This project values **correctness, honesty about evidence, and small useful modules** over volume. Please read this before adding or changing anything.

## Ground rules

1. **Keep the core portable.** `skills/caliper/SKILL.md`, `core/`, `profiling/`, `languages/`, `benchmarks/`, `patterns/`, and `templates/` must not depend on a particular agent. Agent specifics belong only in `skills/caliper/adapters/`.
2. **No invented facts.** Do not invent tool flags, configuration keys, hook names, or output. If a detail depends on a version, say "verify against the official documentation" and give the place to verify.
3. **No fabricated evidence in examples.** Measured numbers must come from real runs and say how they were produced. Otherwise use placeholders and label the example as not executed.
4. **No universal performance thresholds.** Budgets are derived from requirements and measured variance ([performance-budgets.md](skills/caliper/benchmarks/performance-budgets.md)).
5. **Correctness first.** Advice that could change behavior, precision, or security must say so and name the tier.
6. **No empty or superficial files.** Every module must be actionable and say *when and why*, not only list tools.
7. **No copied third-party text.** Rewrite ideas in your own words. If you must reuse third-party material, confirm its licence permits it, preserve the notice, and record it in [SOURCES-AND-INTEGRATION.md](SOURCES-AND-INTEGRATION.md). If compatibility cannot be established, link instead.
8. **Style:** American English spelling (matching file names such as `optimization-workflow.md`), Markdown, ASCII filenames in lowercase with hyphens, relative links, UTF-8, no local absolute paths, short sentences, imperative voice for instructions.

## Before you open a pull request

```bash
python3 -B skills/caliper/tests/validate_package.py
python3 scripts/check_repo_docs.py
python3 scripts/check_identity.py
```

All checks must pass. `check_identity.py` fails if the legacy hyphenated skill identifier appears outside allowlisted historical files and warns on the legacy title-case product name for human review. Update [CHANGELOG.md](CHANGELOG.md). If you change tier rules, validation rules, or workflow steps, re-read [scenario-tests.md](skills/caliper/tests/scenario-tests.md) for contradictions and describe the change in the pull request.

## Adding a language module

Create `skills/caliper/languages/<language>.md` (lowercase, hyphenated). Include, in this order:

1. Common performance bottlenecks.
2. Profiling tools: what each is for and **when** to use it.
3. Benchmarking tools and how to avoid their pitfalls.
4. Common optimization opportunities, highest level first.
5. Runtime-specific considerations (JIT, GC, concurrency model, build modes).
6. Common mistakes.
7. Correctness and safety concerns (including numeric behavior).
8. An example workflow.

Then: link it from the language routing line and module index in [SKILL.md](skills/caliper/SKILL.md), add it to the stack table in [stack-detection.md](skills/caliper/core/stack-detection.md), and add it to `EXPECTED_MODULES` in [validate_package.py](skills/caliper/tests/validate_package.py). Mention it in the README and CHANGELOG. Use [python.md](skills/caliper/languages/python.md) as a model of depth.

## Adding a profiling tool

Do not add a standalone file per tool. Add the tool to the relevant module (for example [cpu.md](skills/caliper/profiling/cpu.md)) in the "tools by question" table with: the question it answers, when to prefer it, platform limits, overhead, and safety notes (permissions, production use). Add language-specific usage to the language module. If a tool needs installation, state that the agent must ask first.

## Adding a benchmark workflow

Add it to the relevant file under `skills/caliper/benchmarks/`, or create a new file only if it is a distinct responsibility. It must cover: what question it answers, setup and environment control, warm-up, repetition, noise handling, how to interpret results, and failure modes. Link statistical guidance from [statistical-validity.md](skills/caliper/benchmarks/statistical-validity.md) rather than restating it.

## Adding or changing an agent adapter

1. Create or edit `skills/caliper/adapters/<agent>.md`; keep it small.
2. Verify every path, command, and behavior against the agent's **official** documentation, and cite where you checked and when.
3. Separate what is **native**, what **needs configuration**, and what is **unavailable**.
4. Do not invent configuration schemas or hook names. If you ship a hook or plugin manifest, it must match documented schemas for named versions and be tested; put it under `skills/caliper/adapters/` and keep the core independent.
5. Update the matrix in [portable-agents.md](skills/caliper/adapters/portable-agents.md) and the README installation table.

## Adding patterns, templates, and examples

- Patterns: say how to recognize the problem, the fix, the cautions, and the tier. Link to the profiling module that finds it.
- Templates: placeholders in angle brackets; include rules about honesty and when to use.
- Examples: include real measurements only if you actually ran the code, and say how. Otherwise mark the example as a structure demonstration.

## Reporting problems

Open an issue with the agent and version, the prompt, what the agent did, and what you expected. Examples of valuable reports: fabricated numbers, a wrong tier, an unsafe suggestion, a stale adapter detail, or a broken link.

## Licence

By contributing you agree that your contribution is released under the project's [MIT licence](LICENSE).
