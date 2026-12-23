# Report: X9 BEFORE run (`609559b-609559b`)

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete (`proof/suite-frozen` pushed at `609559b`; **full 30-cell `BEFORE` matrix** ran in [`51432478884`](https://github.com/Jayfraggs/caliper/actions/runs/51432478884); **1,297 records** downloaded unmodified with SHA-256 manifest verified; **`0` unclassified rows** in `triage-before.md`)
- **Green areas:** **`canary` `90/90` PASS**, **`corpus` `4/4` PASS**.
- **Top bugs queued for X10:** `X3-5` (POSIX `FileLock` unlink race), `X3-7` (Windows `cp1252` `UnicodeEncodeError`), `X5-2` (`validate` invalid UTF-8 crash), `X5-3` (`validate` missing raw silent pass), `X5-5` (Windows concurrent `baseline create` `PermissionError`), `X3-6` (`profile` unknown tool exit `1` vs `8`), `X3-4` (`history events` truncated tail crash), `X4-1`/`X5-1` (RO dir tracebacks), `X4-2`/`X5-4` (invalid `--name` traceback), `X3-1`, `X2-1`, `X3-2`.
- **X8 sabotage CI (`51407431568`):** Linux caught **`5/10`** (`SAB-001, 002, 004, 005, 006`); 5 precision gaps noted (`SAB-003, 007, 008, 009, 010`).
- **Artifacts:** `docs/proof/data/before/609559b-609559b/`, `docs/proof/triage-before.md`, `docs/proof/before-summary.md`, `handoff/caliper-X9.zip`.

## Handoff

- **Branch:** `proof/x9` (from `proof/x8` / `proof/suite-frozen` at `609559b`)
- **Next prompt:** `X10` (`fix loop` — fix the verified product bugs in priority order with zero regressions!)
