# Adapter: Claude Code

Claude Code loads skills from `SKILL.md` folders. This adapter lists install locations and activation. Confirm details against the current official documentation, starting from the documentation index at `https://code.claude.com/docs/llms.txt` (look for the Skills and Hooks pages), because features and version requirements change.

## 1. Install

Skill locations documented by Claude Code (research checked November 2026):

| Scope | Location |
|---|---|
| Personal (all your projects) | `~/.claude/skills/performance-engineer/SKILL.md` |
| Project (shared with the repo) | `.claude/skills/performance-engineer/SKILL.md` |
| Plugin | `<plugin>/skills/performance-engineer/SKILL.md` where the plugin is enabled |

Examples (the destination folder must be named `performance-engineer`):

```
# personal
git clone <your-repo-url> ~/.claude/skills/performance-engineer

# project-scoped
git clone <your-repo-url> .claude/skills/performance-engineer
```

If you prefer a clean copy without Git metadata, clone elsewhere, then copy the folder's contents (including all subfolders) into the destination and delete the `.git` directory there. Claude Code watches skill folders for changes, but creating a brand-new top-level skills directory may need a session restart.

## 2. Activate

- **Automatically:** Claude uses the skill when a request matches the `description` (performance, profiling, latency, memory, benchmarks, and so on).
- **Explicitly:** invoke it by name (the directory name becomes the command, for example `/performance-engineer`), then describe the task.
- Example prompts: "Profile why `parse_report` is slow and propose a fix", "Review this diff for performance regressions", "Set up a benchmark baseline for the search function".

## 3. Project instructions

Put the snippet from [portable-agents](portable-agents.md#4-project-instructions-snippet-works-in-agentsmd-claudemd-geminimd-or-similar) into the project's `CLAUDE.md`. This makes activation on performance-sensitive changes a standing instruction.

## 4. Hooks and automation

Claude Code documents lifecycle hooks and a non-interactive mode. This project does **not** ship hook configuration, because hook names, schemas, and matching rules depend on the version you run. To add one:

1. Read the current Hooks documentation for your version.
2. Choose a documented event that fires after file edits or before commits.
3. Keep the hook fast and read-only (for example, list changed files that appear in `perf/hotpaths.md` and remind the agent to apply the skill). Do not auto-run long benchmarks from a hook.
4. Test in a scratch project before enabling.

For scheduled and PR-time checks, prefer CI ([core/continuous-integration](../core/continuous-integration.md)).

## 5. Approvals

Claude Code has its own permission prompts for running commands and editing files; they are independent of Caliper's tiers. Caliper's GREEN/AMBER/RED tiers are an additional layer of judgment: the skill asks before AMBER and RED work even if the tool permission would allow it. Do not pre-approve commands that would perform RED actions (production load tests, schema changes, destructive operations).

## 6. Native, configured, unavailable

| Item | Status |
|---|---|
| Skill folder discovery and description-based activation | Native |
| Explicit invocation by name | Native |
| Project instructions via `CLAUDE.md` | Native |
| Hooks | Native feature; configuration is yours (verify against docs) |
| Scheduled runs | Via CI or external scheduling; verify the agent's non-interactive options |
| Built-in benchmark or profiler integration | Unavailable; the skill uses your project's tools through the shell |

## 7. Verify

Start a new session, list skills (use the agent's own skills listing or help), confirm `performance-engineer` is present, then run a scenario from [tests/scenario-tests](../tests/scenario-tests.md).
