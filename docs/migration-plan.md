# V1 to V2 Migration Plan

## 1. What V1 Users Must Do

1. **New skill location:** In V1, the repository root was the skill folder (`git clone ... <skills>/performance-engineer`). In V2, the skill lives at `skills/caliper/`. Clone the repository anywhere and copy (or symlink) `skills/caliper/` into your agent's skills directory as `caliper/`.
2. **Renamed skill and invocation:** The skill `name` is now `caliper` (intended explicit invocation `/caliper`). Remove any old `performance-engineer` folder from your agent's skills directory so names do not conflict.
3. **Toolkit installation (planned P4/P10):** Once the Python toolkit is built, install `caliper-perf` (provisional distribution name, D-05) alongside the skill. Until then, the Markdown skill works standalone.

## 2. V1 to V2 Content Mapping

| V1 path | V2 path | Disposition |
|---|---|---|
| `SKILL.md` | `skills/caliper/SKILL.md` | Renamed to `caliper`; toolkit routing added in P9 |
| `core/` (9 files) | `skills/caliper/core/` | Preserved; aligned with toolkit CLI/safety in P9 |
| `profiling/` (9 files) | `skills/caliper/profiling/` | Preserved; aligned with P5 profiler adapters in P9 |
| `languages/` (8 files) | `skills/caliper/languages/` | Preserved; aligned with P2/P4/P5 adapters in P9 |
| `benchmarks/` (6 files) | `skills/caliper/benchmarks/` | Preserved; `regression-detection.md` & `performance-budgets.md` reconciled with P6 |
| `patterns/` (7 files) | `skills/caliper/patterns/` | Preserved as-is |
| `adapters/` (5 files) | `skills/caliper/adapters/` | Renamed to `caliper`, marked `Documented` in P0; re-verified + Antigravity added in P9 |
| `templates/` (6 files) | `skills/caliper/templates/` | Skill Markdown templates preserved; toolkit YAML/JSON templates added at root `templates/` later |
| `examples/` (5 files) | `skills/caliper/examples/` | Preserved as-is |
| `tests/` (5 files) | `skills/caliper/tests/` | Validator scoped to `skills/caliper/`; live agent scenarios run in P9 |
| `Docs/` (3 files) | `docs/history/v1/` | Archived with historical banner |

## 3. Planned Config Schema Evolution (`.caliper/config.yaml`)

Config keys ship **only** in the stage that implements and tests their behavior (D-08, D-16):

| Config Schema | Stage | Keys Introduced |
|---|---|---|
| `1.0` | P1 | `schema_version`, `project.*`, `platform.target`, `storage.{backend,directory}`, `safety.*` (except `max_parallel_benchmarks`) |
| `1.1` | P3 | Adds `benchmarking.*`, `storage.retain_raw_data`, `safety.max_parallel_benchmarks` (with registered migration from `1.0`) |
| `1.2` | P5 | Adds `profiling.*` |
| `1.3` | P6 | Adds `analysis.*`, `regression.*` |
| `1.4` | P7 | Adds `optimisation.*` (`auto_revert_failed_changes` accepted only as `false`, D-23) |
| `1.5` | P8 | Adds `storage.sqlite_index`, `reporting.*` |

## 4. Compatibility Matrix Skeleton (to be completed in P9)

| Component | Version | Compatible With | Status |
|---|---|---|---|
| Skill (`skills/caliper/`) | `1.0.0` (P0) → `2.0.0` (P9) | Standalone (P0–P8); Toolkit `2.0.0rc1+` (P9) | Static-validated |
| Toolkit (`caliper-perf`) | `2.0.0a1` (P4) → `2.0.0` (P10) | Config schema `1.0`–`1.5` | Planned |
| Config schema | `1.0` (P1) → `1.5` (P8) | Auto-migrated with `.caliper/backups/` | Planned |
| Adapters (`claude-code`, `opencode`, `codex`, `gemini-cli`, `antigravity`, `portable-agents`) | P0 (`Documented`) → P9 | Agent-specific | `Documented` (unverified) |
