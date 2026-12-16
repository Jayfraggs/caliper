# Skill ↔ Toolkit Compatibility Matrix

| Skill Version | Supported Toolkit Range | Config Schema | Record Schemas |
|---|---|---|---|
| `2.0.0` | `>=2.0.0rc1,<3.0.0` | `1.5` | `project/1.0`, `benchmark/1.0`, `baseline/1.0`, `profile/1.0`, `regression/1.0`, `experiment/1.0`, `report/1.0` |

## Detection Algorithm

1. Run `caliper doctor --json`.
2. Parse `toolkit_version` and `config_schema`.
3. If the command fails, `toolkit_version` is missing (pre-`2.0.0rc1` toolkit), `toolkit_version` is `< 2.0.0rc1` or `>= 3.0.0`, or `config_schema != "1.5"`:
   - Fall back to **Manual mode** immediately.
   - Tell the user the detected vs required version and how to upgrade (`pip install --upgrade caliper-perf`) or migrate config (`caliper init --force` / `caliper validate`).
