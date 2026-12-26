# Security Policy

## Supported Versions

| Version | Supported |
| --- | --- |
| `2.0.0rc1` (current release candidate) | Yes |
| `< 2.0.0` (V1 skill) | No |

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Use **GitHub Private Vulnerability Reporting** on this repository:
1. Open the repository on GitHub (`https://github.com/Jayfraggs/caliper`).
2. Navigate to **Security → Advisories → Report a vulnerability** *(UI path may have changed)*.
3. Include a minimal reproduction, affected version, OS/Python version, and impact assessment.

> **Maintainer setup note:** Ensure Private Vulnerability Reporting is enabled under **Settings → Code security** *(UI path may have changed)*.

## Scope

In scope:
- Command execution safety boundaries in `caliper.execution.runner.CommandRunner`
- Safety policy enforcement and approval bypasses in `caliper.safety`
- Path traversal / symlink escapes in `caliper.detection` or `caliper.storage`
- Unsafe YAML/XML deserialization or secret leakage in logs/records
- Shell/script injection or unintended permission escalation in `action.yml` (default `comment: "false"` requires only `contents: read`)

Out of scope:
- Performance or bugs inside user-defined benchmark commands themselves
- Vulnerabilities in optional external profilers/benchmark frameworks (report upstream)
