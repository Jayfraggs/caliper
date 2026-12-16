# Safety & Permission Boundaries

Caliper enforces guarded autonomy (`GREEN`, `AMBER`, `RED`) in `caliper.safety.SafetyPolicy` and routes toolkit subprocesses through `CommandRunner`. See [../core/risk-classification.md](../core/risk-classification.md) for tier definitions.

## Enforced by Caliper CLI

- **Production targets:** Denied by default (`safety.allow_production_targets: false`, exit `7`).
- **Approval checkpoints:** `AMBER` and `RED` toolkit actions (`caliper optimise approve`, `caliper history prune --apply`) require explicit approval; non-interactive runs default to deny (exit `7`).
- **Diff-based escalation:** `caliper optimise record-change` escalates dependency manifest edits to `AMBER` and removed/skipped tests or sensitive file patterns to `RED`.
- **Correctness gates:** Hard gates block `caliper optimise candidate` and `caliper optimise decide --decision keep` unless correctness checks pass (exit `5` or `7`).

## Advisory (Host Agent Responsibility)

- Direct file edits or shell commands executed by the host agent outside `caliper` are governed by the host agent's own permission prompts.
- Never bypass Caliper's `AMBER`/`RED` approval rules when editing files directly.
