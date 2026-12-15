# Template: Performance Ledger

An append-only log of every optimization attempt, kept in the project as `perf/ledger.md`. Reverted work leaves no trace in version control, so without a ledger the same dead idea gets retried. Record kept, reverted, inconclusive, rejected, and declined attempts alike.

```markdown
# Performance ledger

| Date | Area | Idea | Evidence before | Result (metric before -> after, spread, n) | Verdict | Tier / approval | Why | Commit or PR |
|---|---|---|---|---|---|---|---|---|
| <YYYY-MM-DD> | <function or module> | <one-line idea> | <profile or benchmark ref> | <measured numbers> | <kept | reverted | inconclusive | rejected | declined> | <GREEN | AMBER | RED; approver> | <reason> | <ref> |
```

## Verdict meanings

- **kept:** measurable improvement beyond noise, correctness evidence intact.
- **reverted:** worse, or no better, or not worth its complexity.
- **inconclusive:** within noise; not claimed as a win; reverted unless better measurement is planned (say which).
- **rejected:** faster but behavior or correctness failed; include the failing input.
- **declined:** an AMBER or RED proposal the owner did not approve; do not re-propose without new evidence.

## Rules

- Append, never rewrite history; correct mistakes with a new entry that references the old one.
- Read the ledger before proposing an experiment, so dead ideas stay dead.
- Include numbers, not adjectives. Use "not measured" when it applies.
- Keep entries short; link to artifacts for detail.
- See [core/optimization-workflow](../core/optimization-workflow.md).
