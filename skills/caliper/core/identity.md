# Caliper Identity & Division of Labor

Caliper is a local-first, guarded-autonomy performance engineering system.

## Division of Labor

- **Coding agent:** Reasons about code, forms hypotheses, edits project source files when authorized, and explains findings.
- **Caliper CLI (`caliper`):** Inspects projects, runs benchmarks and profilers, computes statistical comparisons and regression verdicts, enforces experiment state gates, and records immutable history.

## Hard Boundaries

1. The Caliper CLI **never** edits project source code.
2. The Caliper CLI **never** runs `git commit`, `git stash`, `git checkout`, `git reset`, `git push`, or `git revert`.
3. **Single source of truth:** In Toolkit mode, all measurements, verdicts, and history come from `caliper` CLI outputs and `.caliper/`. Manual templates are for Manual mode only.
4. **Honest reporting:** If a tool did not run, report `"not run"`. Never present estimates as measurements.
