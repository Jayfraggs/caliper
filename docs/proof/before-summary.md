# BEFORE Summary (`609559b-609559b`)

- **Run:** [`51432478884`](https://github.com/Jayfraggs/caliper/actions/runs/51432478884) (`30` cells, `7` areas, **1,297** total test records)
- **Product `B` = Suite `S`:** `609559b76d08ea40a756ee6d1769cd64c95097cf` (`proof/suite-frozen`)
- **Dataset:** `docs/proof/data/before/609559b-609559b/` (unmodified, SHA-256 verified against `manifest.json`)

## Counts by area

| Area | Pass | Fail | Expected-Unsupported | Not-Applicable |
|---|---:|---:|---:|---:|
| `canary` | **90** | 0 | 0 | 0 |
| `corpus` | **4** | 0 | 0 | 0 |
| `scenario` | 249 | 24 | 18 | 21 |
| `conformance` | 129 | 45 | 3 | 0 |
| `platform` | 519 | 57 | 9 | 36 |
| `chaos` | 59 | 15 | 0 | 4 |
| `stats` | 7 | 2 | 0 | 0 |

## Recall check: 6 known P9 audit findings

| # | P9 Audit Finding | Status in `B` (`609559b`) | Evidence |
|---|---|---|---|
| 1 | Regression results not persisted | Already fixed in `v2/p9b`/`v2/fx1` | `scenario` step 16/17 passes `24/24` cells |
| 2 | Analysis/findings not wired into `profile` | Already fixed in `v2/p9b` | `scenario` step 14 passes `24/24` cells |
| 3 | No-budget compare returns `INCONCLUSIVE` instead of at most `WARNING` | Already fixed (D-19) | S-E `test_verdict_decision_table_and_policy_exit_matrix` passes `3/3` OSes |
| 4 | No baseline labels / `latest` unresolved | Already fixed in `v2/p9b` | `scenario` step 5 passes `24/24` cells |
| 5 | Nested `.NET` project not discovered | Already fixed in `v2/p9b`/`v2/fx1` | S-H `monorepo` passes `3/3` OSes |
| 6 | Process-tree kill treats zombies as alive | Already fixed in `v2/p9b` | `scenario` step 11 passes `24/24` cells |

## Headline X10 fix backlog (ordered by severity)

1. **X3-5 (HIGH):** `FileLock.acquire()` POSIX stale-PID unlink race (`src/caliper/storage/locking.py`)
2. **X3-7 (HIGH, Windows):** `UnicodeEncodeError` on `cp1252` stdout (`history trends` sparkline `▄` & non-ASCII paths)
3. **X5-2 (HIGH):** `validate` unhandled `UnicodeDecodeError` traceback on invalid UTF-8
4. **X5-3 (HIGH):** `validate` silent exit `0` when raw samples file is deleted
5. **X5-5 (Windows):** concurrent `baseline create` `PermissionError` replacing `current.json`
6. **X3-6:** `profile --tool <unknown> -- <cmd>` crashes exit `1` instead of exit `8`
7. **X3-4:** `history events --json` unhandled `JSONDecodeError` on truncated tail line
8. **X4-1 / X5-1:** `init` / `benchmark new` unhandled `PermissionError` traceback on read-only dirs
9. **X4-2 / X5-4:** `benchmark new --name <invalid>` unhandled `ValidationError` traceback (should exit `2`)
10. **X3-1:** `analysis.minimum_samples: 1` accepted (docs require `>= 2`)
11. **X2-1:** `benchmark validate --file bad.yaml` exits `5` instead of `2`
12. **X3-2:** `validate` does not auto-migrate historical `1.0`–`1.6` configs with backup
