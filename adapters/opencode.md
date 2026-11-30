# Adapter: OpenCode

OpenCode discovers skills from `SKILL.md` folders and loads them on demand through a built-in `skill` tool. Confirm details in the official documentation (`https://opencode.ai/docs/skills`), because OpenCode evolves quickly.

## 1. Install

OpenCode searches these locations (research checked November 2026):

| Scope | Location |
|---|---|
| Project | `.opencode/skills/performance-engineer/SKILL.md` |
| Global | `~/.config/opencode/skills/performance-engineer/SKILL.md` |
| Project, Claude-compatible | `.claude/skills/performance-engineer/SKILL.md` |
| Global, Claude-compatible | `~/.claude/skills/performance-engineer/SKILL.md` |
| Project / global, agent-compatible | `.agents/skills/performance-engineer/SKILL.md` and `~/.agents/skills/performance-engineer/SKILL.md` |

For project-local paths OpenCode walks up from the working directory to the Git worktree root. The folder name must be `performance-engineer` and match the `name` in the frontmatter; skill names must be unique across locations.

```
git clone <your-repo-url> .opencode/skills/performance-engineer
```

If you already use Claude Code with the skill in `.claude/skills/`, OpenCode can read that copy: no second install is needed.

## 2. Activate

OpenCode lists available skills (name and description) in the skill tool's description; the model calls the tool to load the full instructions. Ask naturally ("why is this endpoint slow?") or name the skill ("use the performance-engineer skill to review this change").

If the skill does not appear, check: `SKILL.md` is spelled in capitals; the frontmatter has `name` and `description`; the name is unique; permissions do not deny it.

## 3. Project instructions

Put the snippet from [portable-agents](portable-agents.md#4-project-instructions-snippet-works-in-agentsmd-claudemd-geminimd-or-similar) into the project's `AGENTS.md`.

## 4. Permissions

OpenCode can control skill access with pattern-based permissions in its configuration (allow, deny, or ask per skill name). If your setup requires prompts for new skills, use `ask` for `performance-engineer`; consult the current docs for the exact schema before editing the configuration. These permissions govern whether a skill may load, not what Caliper's tiers allow it to do.

## 5. Automation

This project ships no OpenCode plugin or hook configuration. If you need event-driven behavior, read OpenCode's current documentation for plugins and commands and implement only what it documents. For PR-time and scheduled checks, use CI ([core/continuous-integration](../core/continuous-integration.md)).

## 6. Native, configured, unavailable

| Item | Status |
|---|---|
| Skill discovery and on-demand loading via the `skill` tool | Native |
| Reading `.claude/skills` and `.agents/skills` | Native (per OpenCode docs) |
| Project instructions via `AGENTS.md` | Native |
| Skill permissions | Needs configuration (optional) |
| Hooks and event automation | Verify against current docs; not provided here |
| Built-in profiler or benchmark integration | Unavailable; use project tools through the shell |

## 7. Verify

Start OpenCode in a project, check that `performance-engineer` is among available skills, and run a scenario from [tests/scenario-tests](../tests/scenario-tests.md).
