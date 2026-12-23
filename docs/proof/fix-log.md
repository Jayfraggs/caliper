# X10 Fix Log

- **Branch:** `proof/x10` (branched from `proof/x9` at `fd3ae11`)
- **Frozen Suite Ref:** `proof/suite-frozen` (`609559b76d08ea40a756ee6d1769cd64c95097cf`) — unmodified
- **Files Modified:** `src/caliper/` only (10 source files)

## Iteration 1 — Surgical Product Fixes

Applied minimal fixes for all verified `PRODUCT_BUG` items from `docs/proof/triage-before.md`:

1. `src/caliper/storage/locking.py` — `X3-5`: guard stale-PID lockfile unlink to `sys.platform == "win32"`.
2. `src/caliper/profiling/engine.py` — `X3-6`: wrap `self.registry.get(tool)` `KeyError` into `ProfilerUnavailableError`.
3. `src/caliper/history/queries.py` — `X3-4`: catch `json.JSONDecodeError` (and non-dict entries) in `query_events()`.
4. `src/caliper/cli/support.py` — `X3-7`: `ensure_ascii=True` fallback in `emit_json()` when stdout encoding cannot represent output.
5. `src/caliper/cli/history.py` — `X3-7`: ASCII sparkline fallback (`._-=+*#%`) when stdout encoding cannot represent Unicode block chars.
6. `src/caliper/config/schema.py` — `X3-1`: `AnalysisConfig.minimum_samples` changed from `ge=1` to `ge=2`.
7. `src/caliper/config/loader.py`, `src/caliper/storage/json_storage.py`, `src/caliper/history/chain.py`, `src/caliper/cli/__init__.py` — `X5-2`: handle `UnicodeDecodeError` cleanly across config, JSON/JSONL storage, hash chain verifier, and checkpoint reads.
8. `src/caliper/cli/__init__.py` — `X4-1`: catch `OSError` in `init_cmd()` and emit clean JSON/text error without traceback.
9. `src/caliper/benchmarking/store.py` — `X5-3` (report missing raw sample files in `validate_runs_and_baselines()`) and `X5-5` (serialize `create_baseline()` `current.json` updates under `FileLock`).
10. `src/caliper/cli/benchmark.py` — `X4-2`/`X5-4` (catch `ValidationError` → exit `2`), `X5-1` (catch `OSError` → clean exit `1`), and `X2-1` (exit `2` on invalid definition files, keeping exit `5` for stored-run corruption).

## Verification Results (Local Linux)

- `.venv/bin/ruff format --check src/`: **PASS**
- `.venv/bin/ruff check src/`: **PASS**
- `.venv/bin/mypy --strict src`: **PASS** (`121` source files)
- `.venv/bin/pytest -q`: **`238 passed, 1 skipped, 274 deselected`** (zero regressions)
- Affected proof tests (conformance + chaos + platform paths/shells): **`54 passed, 9 failed`**
  - All fixed `PRODUCT_BUG` tests flipped **FAIL → PASS**.
  - Remaining `9` local failures: `7` × `X3-2` (`SPEC_GAP`), `1` × `X3-3` (`SPEC_GAP`), `1` × `X4-2` (`test_pythonutf8_zero_with_non_ascii_benchmark_name`, now returns clean JSON exit `2` with no `UnicodeEncodeError`, rejecting non-ASCII slug per schema).
