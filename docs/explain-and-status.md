# `caliper explain` and `caliper status` (I3)

Two read-only, deterministic commands (no LLM calls, never modify stored records).

## `caliper explain` (`caliper.explain/1`)

```bash
caliper explain --exit-code 4
caliper explain latest --json
caliper explain cmp-<id>
caliper explain run-<id>
```

- Wording rules: never uses `"proves"`, `"definitely"`, or `"guaranteed"`.
- `INCONCLUSIVE` is explained as insufficient evidence (not "fine"); `WARNING` as "investigate".
- Output includes `{schema, summary, reasons, evidence, what_would_change, next_steps, sources}`.

## `caliper status` (`caliper.status/1`)

```bash
caliper status
caliper status --json
caliper status --strict
```

- Summarizes latest runs, baselines (age), verdicts, and an ordered **attention** list: failed/interrupted runs, stale baselines (`> 30` days by default), `FAIL`/`WARNING`/`INCONCLUSIVE` verdicts, and history chain breaks.
- Exits `0` normally; with `--strict`, exits `6` (`INCONCLUSIVE`) if the attention list is non-empty.
