# Skill Architecture & V1/V2 Module Mapping

`skills/caliper/SKILL.md` is a V2 router that drives the `caliper` CLI in **Toolkit mode** (`caliper doctor --json`) and degrades cleanly to **Manual mode** when the toolkit is absent or incompatible. Existing V1 method modules are preserved without duplication; new V2 files are added only for CLI-specific workflows, compatibility, and safety boundaries.

## Module Mapping

| Responsibility | File | Role |
|---|---|---|
| Router & mode decision | `skills/caliper/SKILL.md` | Entrypoint (`<= 500` lines), Toolkit vs Manual mode |
| Division of labor | `skills/caliper/core/identity.md` | Agent vs CLI boundaries |
| Mode & capability probing | `skills/caliper/core/capabilities.md` | `caliper doctor --json` & `integrations --json` |
| Compatibility rules | `skills/caliper/compatibility.md` | Version/schema matrix (`2.0.0rc1`, config `1.5`) |
| Permissions boundary | `skills/caliper/safety/permissions.md` | Caliper-enforced vs host-agent advisory |
| CLI workflows | `skills/caliper/workflows/*.md` | `inspect`, `profile`, `benchmark`, `optimise`, `regression`, `report` |
| Method & language guides | `skills/caliper/{core,profiling,languages,patterns,benchmarks}/` | V1 domain knowledge (linked, not duplicated) |
| Manual-mode templates | `skills/caliper/templates/` | Used in Manual mode only |

## CLI Workflow Verification

All CLI invocations across `skills/caliper/**/*.md` are verified against the live `caliper --help` command and subcommand tree by `tests/test_skill_package_p9.py::test_skill_cli_commands_exist_in_help_tree`.
The end-to-end `init -> inspect -> benchmark -> regression -> optimise -> report -> validate` workflow is exercised against real P4/P6/P7/P8 components in `tests/test_optimisation_p7.py` and `tests/test_history_and_reporting_p8.py`.
