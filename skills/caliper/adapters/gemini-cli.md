# Adapter: Gemini CLI

> **Status: Documented. Not verified against the current official docs or a running agent. Re-verification is scheduled for P9.**

Gemini CLI supports Agent Skills as on-demand expertise, separate from always-loaded context files such as `GEMINI.md`. Confirm details in the official documentation in the Gemini CLI repository (the Agent Skills page under the CLI docs), because commands and flags evolve.

## 1. Install

Discovery tiers documented by Gemini CLI (research checked November 2026), from lowest to highest precedence: built-in, extension skills, user skills, workspace skills.

| Scope | Location |
|---|---|
| User | `~/.gemini/skills/caliper/` or the alias `~/.agents/skills/caliper/` |
| Workspace (shared via version control) | `.gemini/skills/caliper/` or the alias `.agents/skills/caliper/` |

Within one tier the `.agents/skills/` alias takes precedence over `.gemini/skills/`. Clone the repository anywhere, then copy `skills/caliper` into the skills folder:

```bash
# Linux / macOS
git clone https://github.com/Jayfraggs/caliper.git /tmp/caliper-repo
cp -R /tmp/caliper-repo/skills/caliper .gemini/skills/caliper
```

```powershell
# Windows PowerShell
git clone https://github.com/Jayfraggs/caliper.git $env:TEMP\caliper-repo
Copy-Item -Recurse $env:TEMP\caliper-repo\skills\caliper .gemini\skills\caliper
```

You can also symlink `skills/caliper` if you keep a local clone (on Windows, directory symlinks require Developer Mode or an elevated shell). Gemini CLI also documents a skills management command that can install from a Git repository or a local directory, link a local folder, and uninstall, with a `--scope` of `user` or `workspace`; check the current CLI reference before relying on it.

## 2. Activate

At session start Gemini CLI injects each enabled skill's name and description into context. When a task matches (or when invoked explicitly; `/caliper` is the intended invocation across Caliper adapters, though the exact trigger mechanism differs by agent), the model calls an `activate_skill` tool; the CLI shows a **consent prompt** naming the skill and the directory it will gain access to, and on approval adds the `SKILL.md` body and folder structure to the conversation and allows reading bundled files. Because the skill loads additional modules by relative path, approve the directory access when prompted.

Useful in-session commands (per the docs): `/skills list`, `/skills reload`, `/skills enable`, `/skills disable`. After adding the skill, reload or restart.

## 3. Project instructions

Put the snippet from [portable-agents](portable-agents.md#4-project-instructions-snippet-works-in-agentsmd-claudemd-geminimd-or-similar) into `GEMINI.md`. It is always in context and tells the agent when to use the skill.

## 4. Automation

Gemini CLI may offer extensions and non-interactive modes; this project ships neither extension manifests nor hook configuration, to avoid inventing schemas. Verify what your version documents. Use CI for PR-time and scheduled checks ([core/continuous-integration](../core/continuous-integration.md)). In non-interactive runs, apply the headless rule: GREEN only, proposals for AMBER and RED.

## 5. Approvals

The CLI's consent prompt for skill activation and its tool-confirmation behavior are separate from Caliper's tiers. Do not use automatic approval modes for sessions where AMBER or RED work could occur.

## 6. Native, configured, unavailable

| Item | Status |
|---|---|
| Skill discovery with description-based activation | Native |
| Consent prompt on activation | Native |
| Project instructions via `GEMINI.md` | Native |
| Skill management commands | Native; verify flags |
| Hooks and extension packaging | Verify against current docs; not provided here |
| Built-in profiler or benchmark integration | Unavailable; use project tools via the shell |

## 7. Verify

Run `/skills list`, confirm `caliper` is enabled, then run a scenario from [tests/scenario-tests](../tests/scenario-tests.md).
