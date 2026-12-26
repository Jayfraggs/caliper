# AFTER Dataset (v2): `c7e1734-c7e1734`

- **Product commit (`A`):** `c7e1734c6bb74445f1bc9be817bcd51b73aac945`
- **Frozen suite commit (`proof/suite-frozen-v2`):** `c7e1734c6bb74445f1bc9be817bcd51b73aac945`
- **Core `Tests` CI (10/10 green, incl. `test_only_execution_runner_imports_subprocess`):** [`51979664896`](https://github.com/Jayfraggs/caliper/actions/runs/51979664896) (`run_attempt=2`; retried `macos-latest / Python 3.12` after a transient macOS `top` CPU spike in `test_optimisation_p7.py`).
- **BEFORE-1 run:** [`51979673032`](https://github.com/Jayfraggs/caliper/actions/runs/51979673032) (`docs/proof/data/before-1/609559b-c7e1734`) — `1,333` records (`781` pass, `104` fail, `21` expected-unsupported, `427` not-applicable)
- **AFTER runs (`K = 3`, all green, SHA-256 verified):**
  - `run-1/`: [`51979676195`](https://github.com/Jayfraggs/caliper/actions/runs/51979676195) (`run_attempt=2`; retried 2 transient macOS cells) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-2/`: [`51979679266`](https://github.com/Jayfraggs/caliper/actions/runs/51979679266) (`run_attempt=3`; retried 2 transient macOS cells) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-3/`: [`51979682272`](https://github.com/Jayfraggs/caliper/actions/runs/51979682272) (`run_attempt=2`; retried 1 transient macOS cell) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
- **Sabotage (`sabotage/`, top-level `sabotage.json` from Windows):** [`51979666387`](https://github.com/Jayfraggs/caliper/actions/runs/51979666387) (`os` and `run_id` embedded)
  - Linux: **41/41 caught** (`survived=0`, `all_caught=true`)
  - macOS: **41/41 caught** (`survived=0`, `all_caught=true`)
  - Windows: **42/42 caught** (`survived=0`, `all_caught=true`)
- **Full pre-registered stats campaign (`stats/`, top-level `stats.json` from macOS — highest warn rate of the 3 OSes):** [`51979669977`](https://github.com/Jayfraggs/caliper/actions/runs/51979669977) (`mode=full`, `aa_pairs=200`, `noisy_neighbour_pairs=75`, Option-1 1.0% deadband + Option-C instantaneous `cpu_utilization_pct` via `CommandRunner` on macOS, `inconclusive_or_flagged_must_exceed_quiet_aa` enforced)
  - Linux: **PASS** — `aa_no_budget` warn `1/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `0/200`
  - macOS: **PASS** — `aa_no_budget` warn `14/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `3/200`
  - Windows: **PASS** — `aa_no_budget` warn `0/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `0/200`

## Mechanical Comparison (`comparison.json`: BEFORE-1 → AFTER-1)

| Transition | Count |
|---|---:|
| `green->green` | 781 |
| `red->green` | **104** |
| `green->red` | **0** |
| `expected-unsupported->expected-unsupported` | 21 |
| `not-applicable->not-applicable` | 427 |

## Gate Verification

Verified **13/13 rules PASSED (`ok: true`, `failures: []`)** with both system `python3` (no PyYAML) and `.venv/bin/python`:
`1:integrity`, `2:completeness`, `3:zero_red`, `4:repetition`, `5:requirement_coverage`, `6:surface_coverage`, `7:sabotage`, `8:statistics`, `9:before_after_consistency`, `10:provenance`, `11:freshness`, `12:privacy`, `13:honesty_page`.
