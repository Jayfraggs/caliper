# Adapter: OpenAI Codex

> **Status: Documented. Not verified against the current official docs or a running agent. Re-verification is scheduled for P9.**

Codex (CLI, IDE extension, and app) supports Agent Skills and `AGENTS.md` project instructions. Confirm details in the official documentation (`https://developers.openai.com/codex/skills`), since locations, flags, and features change between versions.

## 1. Install

Skill scopes documented by Codex (research checked November 2026):

| Scope | Location |
|---|---|
| Repository | `.agents/skills/caliper/SKILL.md` (Codex scans `.agents/skills` from the working directory up to the repository root) |
| User | `$HOME/.agents/skills/caliper/SKILL.md` |
| Admin and system | Provided by administrators or bundled with Codex |

Some older or alternate instructions mention a `~/.codex/skills` location. If the documented locations do not work for your version, check the troubleshooting section of the official docs rather than guessing.

Clone the repository anywhere, then copy `skills/caliper` into Codex's skills directory:

```bash
# Linux / macOS
git clone https://github.com/Jayfraggs/caliper.git /tmp/caliper-repo
cp -R /tmp/caliper-repo/skills/caliper .agents/skills/caliper
```

```powershell
# Windows PowerShell
git clone https://github.com/Jayfraggs/caliper.git $env:TEMP\caliper-repo
Copy-Item -Recurse $env:TEMP\caliper-repo\skills\caliper .agents\skills\caliper
```

You can also symlink `skills/caliper` if you keep a local clone (on Windows, directory symlinks require Developer Mode or an elevated shell). The folder name must be `caliper`. Codex requires `name` and `description` in the frontmatter, and reports validation errors at startup for over-long or multi-line values; this skill's description is single-line and within the limits of the Agent Skills specification. Restart Codex if a new skill does not appear.

Skills can also be distributed as plugins; this project does not provide a plugin manifest, to avoid inventing a schema. Check the plugin documentation if you want one.

## 2. Activate

Codex starts with each skill's name, description, and path, and loads the full `SKILL.md` when it decides to use it. It can match the description implicitly, or you can mention the skill explicitly (`/caliper` is the intended invocation across Caliper adapters; Codex's documentation also describes a `$`-prefixed mention syntax such as `$caliper` — verify for your version).

## 3. Project instructions

Put the snippet from [portable-agents](portable-agents.md#4-project-instructions-snippet-works-in-agentsmd-claudemd-geminimd-or-similar) into the project's `AGENTS.md`. OpenAI's own guidance describes combining `AGENTS.md` policy with repository skills so skills run at the right moments.

## 4. Disabling or configuring

Codex can disable a skill without deleting it through its configuration file (see the official docs for the current format). An optional `agents/openai.yaml` can carry UI metadata and invocation policy; this project does not include one.

## 5. Automation

Codex has a non-interactive mode and a GitHub Action in OpenAI's documentation, and may offer hooks depending on version and feature flags. This project ships no Codex hook or CI configuration. Check the official docs, use only documented options, and prefer CI for PR-time and scheduled checks ([core/continuous-integration](../core/continuous-integration.md)). In non-interactive runs, apply the headless rule: GREEN only, proposals for AMBER and RED.

## 6. Sandbox and approvals

Codex has its own sandbox and approval settings for commands and file edits. They are separate from Caliper's tiers. Keep network and write permissions as narrow as the task allows; profiling and benchmarking usually need only local execution. Do not enable settings that would let the agent perform RED actions unattended.

## 7. Native, configured, unavailable

| Item | Status |
|---|---|
| Skill discovery and description-based activation | Native |
| Progressive disclosure | Native |
| Project instructions via `AGENTS.md` | Native |
| Hooks and plugin packaging | Verify against current docs; not provided here |
| Built-in benchmark or profiler integration | Unavailable; use project tools via the shell |

## 8. Verify

Start a new session in the repository, ask Codex which skills are available (or use its skill picker), confirm `caliper`, then run a scenario from [tests/scenario-tests](../tests/scenario-tests.md).
