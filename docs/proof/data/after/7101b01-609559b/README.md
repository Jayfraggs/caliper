# AFTER Dataset: `7101b01-609559b`

- **Product commit (`A`):** `7101b01a4db017e01de68a1884b46d390d1115ce` (`proof/x10`)
- **Frozen suite commit (`S`):** `609559b76d08ea40a756ee6d1769cd64c95097cf` (`proof/suite-frozen`, verified identical to BEFORE `609559b-609559b`)
- **BEFORE run:** [`51432478884`](https://github.com/Jayfraggs/caliper/actions/runs/51432478884) (`docs/proof/data/before/609559b-609559b`)
- **AFTER run 1 (`run-1/`):** [`51446298375`](https://github.com/Jayfraggs/caliper/actions/runs/51446298375) — manifest SHA-256 **VERIFIED** (`1,306` records, unmodified)
- **AFTER runs 2 & 3:** **NOT RUN** (waiting on Windows `PermissionError` fix for `X3-5`/`X3-6`/`X5-5` + `SPEC_GAP` / suite-filter decisions before running `K = 3` consecutive green runs per D-56)

## Mechanical Comparison (`comparison.json`)

| Transition | Count |
|---|---:|
| `green->green` | 1,056 |
| `red->green` | **60** |
| `green->red` | **1** (`test_fixture_spin_within_oracle_tolerance[javascript]` on `ubuntu-x64--python--py3.12` — `ENV_INFRA` runner noise) |
| `red->red` | 83 |
| `new->green` | 15 |
| `expected-unsupported->expected-unsupported` | 30 |
| `not-applicable->not-applicable` | 61 |
