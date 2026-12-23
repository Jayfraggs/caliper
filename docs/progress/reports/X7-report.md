# Report: X7 Real-world corpus and upstream-drift canaries

## TL;DR (10 lines max; this is what the user reads on a phone)

- **Verdict:** complete (`proof/x7` **4/4 PASS** locally in `6.38s`; **`proof.lint` `70/75` reqs covered** — only `F12, P4, P6, Q8, Q9` remain; weekly `proof-canary.yml` added and dispatching once)
- **Built:** `proof/corpus.yaml` (8 real permissively licensed repos with verified 40-char SHAs & SPDX licenses, never vendored per D-65), `tests/proof/corpus/test_{spawn_audit,corpus_detection,contracts}.py`, and `.github/workflows/proof-canary.yml` (informational, `continue-on-error: true`, never pushes or opens issues).
- **X6 CI (`383102b`, [`51402106779`](https://github.com/Jayfraggs/caliper/actions/runs/51402106779)):** macOS **PASS**, Windows **PASS**; Ubuntu caught honest shared-runner false `FAIL` (**Finding X6-1** logged in `docs/proof/findings-during-build.md`).
- **Process-spawn audit (S1):** Shim executables for 19 tools confirmed `inspect`, `inspect --deep`, `integrations`, and `doctor` on the 8-ecosystem `monorepo` emit ONLY allowlisted diagnostic/version probes.
- **Gates:** `ruff` pass / `mypy --strict src` pass (`121` files) / `proof.lint` pass (`103` test funcs, `25` fixtures, **`70/75` reqs covered**, `5` uncovered: `F12, P4, P6, Q8, Q9`).

## Corpus (`proof/corpus.yaml`, verified via GitHub API `2026-12-23`)

| ID | Language | Repository | License | Size (KB) | Pinned SHA | Mode |
|---|---|---|---|---:|---|---|
| `click` | `python` | `pallets/click` | `BSD-3-Clause` | 5,795 | `656c391b...` | `inspect-only` |
| `chalk` | `javascript` | `sindresorhus/chalk` | `MIT` | 1,072 | `96a79b9f...` | `inspect-only` |
| `zod` | `typescript` | `colinhacks/zod` | `MIT` | 27,381 | `03e2223d...` | `inspect-only` |
| `gjson` | `go` | `tidwall/gjson` | `MIT` | 662 | `3a3364cd...` | `inspect-only` |
| `ripgrep` | `rust` | `BurntSushi/ripgrep` | `Unlicense` | 6,007 | `496a9db8...` | `inspect-only` |
| `gson` | `java` | `google/gson` | `Apache-2.0` | 23,756 | `e44a74aa...` | `inspect-only` |
| `newtonsoft-json` | `csharp` | `JamesNK/Newtonsoft.Json` | `MIT` | 27,369 | `52fa3aef...` | `inspect-only` |
| `cjson` | `cpp` (`c/c++`) | `DaveGamble/cJSON` | `MIT` | 2,764 | `6d9f2443...` | `inspect-only` |

## Evidence

### Local gates & X7 corpus run (`Linux x86_64`, Python `3.12.16`)
```text
All checks passed!
Success: no issues found in 121 source files
Proof tests checked: 103 | Fixtures validated: 25 | Covered requirements: 70 | Uncovered: 5
Uncovered requirements (must be empty by X8): F12, P4, P6, Q8, Q9
proof.lint: OK
.venv/bin/pytest -p proof.plugin -m proof --proof-output /tmp/x7-linux.json tests/proof/corpus/
4 passed in 6.38s
```

## Handoff

- **Branch:** `proof/x7` (from `proof/x6` at `383102b`)
- **Archive:** `handoff/caliper-X7.zip`
- **Next prompt:** `X8` (`suite sabotage`)
