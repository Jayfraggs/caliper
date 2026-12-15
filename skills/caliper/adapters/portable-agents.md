# Portable Agents: Using Caliper Anywhere

> **Status: Documented. Not verified against the current official docs or a running agent. Re-verification is scheduled for P9.**

The core skill (`SKILL.md` plus the module folders) is plain Markdown and does not depend on any one agent. This page explains how to use it with **any** coding agent, what each capability needs, and where the agent-specific adapters fit. Agent products change quickly: treat paths and commands here as a starting point and verify them against the agent's current official documentation.

## 1. The one rule that applies everywhere

The folder that contains `SKILL.md` must be named **`caliper`**, matching the `name` field in the frontmatter. Agent Skills tooling expects the directory name and the `name` to match. Clone the repository anywhere, then copy `skills/caliper` into your agent's skills location:

```bash
# Linux / macOS
git clone https://github.com/Jayfraggs/caliper.git /tmp/caliper-repo
cp -R /tmp/caliper-repo/skills/caliper <skills-location>/caliper
```

```powershell
# Windows PowerShell
git clone https://github.com/Jayfraggs/caliper.git $env:TEMP\caliper-repo
Copy-Item -Recurse $env:TEMP\caliper-repo\skills\caliper <skills-location>\caliper
```

You can also symlink `skills/caliper` if you keep a local clone (on Windows, directory symlinks require Developer Mode or an elevated shell). Keep the `skills/caliper/` folder intact (do not copy only `SKILL.md`): the router refers to sibling folders using relative links. `/caliper` is the intended explicit invocation, though exact invocation syntax varies by agent.

## 2. Capability matrix

"Native" means the agent documents the feature. "Needs configuration" means you must set something up. "Verify" means this project has not confirmed the detail for the agent version you run.

| Capability | Claude Code | OpenCode | Codex | Gemini CLI | Generic Markdown agent |
|---|---|---|---|---|---|
| Skill discovery from a `SKILL.md` folder | Native | Native | Native | Native | Maybe; else paste or reference |
| Loading only metadata until needed (progressive disclosure) | Native | Native | Native | Native | No; load files manually |
| Explicit invocation by name | Native | Via the skill tool | Native | Via skill activation | Mention the file in the prompt |
| Project instruction file | `CLAUDE.md` | `AGENTS.md` | `AGENTS.md` | `GEMINI.md` | `AGENTS.md` or the agent's equivalent |
| Lifecycle hooks | Documented by the agent; verify details | Verify | Verify | Verify | Usually unavailable |
| Skill-level permission control | Agent settings | `permission.skill` in config | Agent configuration | Consent prompt on activation | Unavailable |
| Scheduled or background runs | Via CI or the agent's non-interactive mode; verify | Verify | Verify | Verify | CI only |

Details and sources: see each adapter ([claude-code](claude-code.md), [opencode](opencode.md), [codex](codex.md), [gemini-cli](gemini-cli.md)). Where a row says "verify", do not invent configuration keys or hook names; read the official documentation for your installed version and use only what it documents.

## 3. Interoperable skill locations

Several agents also read the shared `.agents/skills/` convention (project) and `~/.agents/skills/` (user). OpenCode additionally reads `.claude/skills/`. If you use more than one agent, a single copy in a location both support avoids duplication; confirm in each agent's docs.

## 4. Project instructions snippet (works in `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, or similar)

Paste into the project's agent-instruction file. This is the main mechanism for *continuous* behavior: it tells the agent when to apply the skill without the user asking every time.

```markdown
## Performance engineering

When a change touches performance-sensitive code (see perf/hotpaths.md if present),
or when asked about speed, latency, throughput, memory, benchmarks or profiling,
use the caliper skill (/caliper).

- Measure before and after; never claim a speedup without evidence.
- Never fabricate profiler or benchmark output; say "not run" when not run.
- Correctness comes first: tests must pass and behavior must be unchanged.
- GREEN changes (local, reversible, behavior-preserving): proceed and report.
- AMBER changes (concurrency, caching, precision, dependencies, build/runtime
  flags, broad refactors): ask first.
- RED changes (production load tests, schema or infrastructure changes, public
  API changes, disabling checks, destructive actions): explicit approval required.
- Follow existing project tooling; ask before installing system-level tools.
```

## 5. If the agent cannot load skills at all

1. Put the instruction snippet above in the agent's instruction file.
2. Tell the agent to read `SKILL.md` first, then only the modules it points to.
3. For a single task, paste or attach `SKILL.md` and the relevant module (for example `core/risk-classification.md` and the language module).
4. Expect weaker automatic triggering; invoke the workflow explicitly ("apply the caliper workflow to this change").

## 6. Making it continuous

No skill runs in the background. Continuous behavior is assembled from these parts; use as many as your environment supports:

1. The `description` field, which lets capable agents activate the skill on performance-related requests.
2. The project instruction snippet above.
3. Optional agent hooks, configured per the agent's documentation, to trigger a review after edits to registered hot paths (keep hooks cheap and non-destructive).
4. CI jobs ([core/continuous-integration](../core/continuous-integration.md)).
5. Regression tests and budgets in the project's own test suite.
6. Existing production observability.

## 7. Approvals in non-interactive modes

Many agents can run headless. In headless runs the agent cannot ask a question, so Caliper's rule is: do GREEN work only, and write AMBER and RED proposals to the report ([core/risk-classification](../core/risk-classification.md)). Do not configure an agent to auto-approve actions that Caliper classifies AMBER or RED.

## 8. Verifying an install

1. Start a fresh session and ask the agent to list available skills (the exact command differs per agent; see the adapter).
2. Confirm `caliper` appears with its description.
3. Ask a small test question ("how would you find why this loop is slow?") and check that it reads `SKILL.md` and follows the workflow.
4. Run one scenario from [tests/scenario-tests](../tests/scenario-tests.md) as a behavioral check. Static package validation does not replace this step ([tests/skill-validation](../tests/skill-validation.md)).
