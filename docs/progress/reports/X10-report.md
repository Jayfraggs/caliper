# X10 Report — Product Fix Loop

- **Verdict:** **PASS (local gates & product unit suite green; AFTER CI dispatched for X11)**
- **Branch:** `proof/x10` (from `proof/x9` at `fd3ae11`)
- **Frozen Suite:** `proof/suite-frozen` (`609559b76d08ea40a756ee6d1769cd64c95097cf`) — **0 edits** to `proof/` or `tests/proof/`.
- **Bugs fixed:** 12 verified root causes (`X2-1`, `X3-1`, `X3-4`, `X3-5`, `X3-6`, `X3-7`, `X4-1`, `X4-2`/`X5-4`, `X5-1`, `X5-2`, `X5-3`, `X5-5`) across 10 files in `src/caliper/`. Details in [`docs/proof/bugs-found.md`](../../proof/bugs-found.md) and [`docs/proof/fix-log.md`](../../proof/fix-log.md).

## Gates & Verification

| Gate | Command | Result |
|---|---|---|
| Format | `.venv/bin/ruff format --check src/` | PASS |
| Lint | `.venv/bin/ruff check src/` | PASS |
| Typecheck | `.venv/bin/mypy --strict src` | PASS (121 files) |
| Unit suite | `.venv/bin/pytest -q` | PASS (`238 passed, 1 skipped, 274 deselected`) |
| Affected proof tests | conformance + chaos + platform paths/shells | `54 passed, 9 failed` (7 × `X3-2` spec gap, 1 × `X3-3` spec gap, 1 × `X4-2` intentional ASCII slug exit `2` with no traceback) |

## Next Step

**X11** — Download and verify the `after-1` CI dataset from `proof-matrix.yml` (`product_ref=proof/x10`, `suite_ref=proof/suite-frozen`) and generate the BEFORE vs AFTER comparison report.
