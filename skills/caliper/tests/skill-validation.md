# Skill Validation

Validation happens at three levels. Be explicit about which one a claim comes from.

## Level 1: static package validation (automated)

```
python3 -B tests/validate_package.py
```

Run from the repository root with Python 3 (standard library only; `-B` avoids creating cache folders). The script checks:

- required files and directories exist, and every expected module exists and is not a stub;
- no junk files (system files, caches, virtual environments), GitHub-safe ASCII filenames, UTF-8 text;
- no local absolute paths; no leftover unfinished-work markers (the validator lists the exact words it looks for);
- `SKILL.md` frontmatter (`name`, `description` length, `compatibility` length), name format, size under 500 lines, and directory name matching the skill name (warns if your clone folder differs);
- every relative link and anchor resolves; every Markdown file is reachable from `SKILL.md` or `README.md`; the README references the logo image;
- no long duplicated lines across files;
- terminology: project and skill names present; GREEN, AMBER, and RED defined in the router and the risk module;
- scenario instruction coverage: for each of the ten scenarios, key instructions exist in the modules that the scenario depends on.

**What it cannot do:** it cannot tell whether instructions are *good*, whether an agent will follow them, whether tool flags are current, or whether two modules contradict each other in prose. It checks presence, not behavior.

## Level 2: manual review (human or agent reading)

Checklist used at packaging time and for contributions:

1. **Contradictions:** tiers for the same action agree across [risk-classification](../core/risk-classification.md), the pattern modules, language modules, and examples (for example, production schema changes are RED everywhere; build-flag changes are AMBER everywhere).
2. **Duplication:** each fact has a home; other files link instead of restating.
3. **Tool accuracy:** commands, tools, and flags match official documentation; anything version-dependent says "verify".
4. **Honesty:** no instruction asks the agent to fabricate output; examples that were not executed say so.
5. **Licensing:** no copied third-party text; attributions in [SOURCES-AND-INTEGRATION](../../../SOURCES-AND-INTEGRATION.md) are accurate.
6. **Portability:** the core contains no agent-specific requirements; adapters hold agent specifics.
7. **Actionability:** a model reading only `SKILL.md` and one module can act without guessing.

## Level 3: agent integration testing (not performed in v1.0.0)

Install the skill in a real agent and run the [scenario tests](scenario-tests.md) using the rubric in [acceptance-criteria](acceptance-criteria.md). This is the only level that shows how an agent behaves. The authors did not run it for this release; scenario results in the matrix are labeled NOT RUN accordingly.

## Known limitations of the validation approach

- Agent behavior depends on the model, version, and surrounding prompts; a pass in one agent does not transfer automatically.
- The validator's phrase checks can be satisfied by text that is present but unhelpful; manual review covers quality.
- Adapter details (paths, commands) can go stale; each adapter lists where to verify them.
- Example documents other than the Python example contain placeholders for measurements because they were not executed.
