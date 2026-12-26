# AFTER Dataset (v2): `d6c355e-d6c355e`

- **Product commit (`A`):** `d6c355e8f0e26abd4d952d9accbff54eb930bfca`
- **Frozen suite commit (`proof/suite-frozen-v2`):** `d6c355e8f0e26abd4d952d9accbff54eb930bfca`
- **BEFORE-1 run:** [`51955275614`](https://github.com/Jayfraggs/caliper/actions/runs/51955275614) (`docs/proof/data/before-1/609559b-d6c355e`) — `1,333` records (`782` pass, `103` fail, `21` expected-unsupported, `427` not-applicable)
- **AFTER runs (`K = 3`, all green, SHA-256 verified):**
  - `run-1/`: [`51955277994`](https://github.com/Jayfraggs/caliper/actions/runs/51955277994) (`run_attempt=1`) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-2/`: [`51971604804`](https://github.com/Jayfraggs/caliper/actions/runs/51971604804) (`run_attempt=3`, `overwrite: true`) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
    - Note: `macos-arm64--javascript--py3.12` failed twice on transient macOS `top` instantaneous CPU spike (`environment comparability is 'different'`); retried via `gh run rerun --failed` and passed cleanly on attempt 3.
  - `run-3/`: [`51955282904`](https://github.com/Jayfraggs/caliper/actions/runs/51955282904) (`run_attempt=1`) — `1,333` records (`885` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
- **Sabotage (`sabotage/`, top-level `sabotage.json` from Windows):** [`51955270577`](https://github.com/Jayfraggs/caliper/actions/runs/51955270577)
  - Linux: **41/41 caught** (`survived=0`, `all_caught=true`)
  - macOS: **41/41 caught** (`survived=0`, `all_caught=true`)
  - Windows: **42/42 caught** (`survived=0`, `all_caught=true`)
- **Full pre-registered stats campaign (`stats/`, top-level `stats.json` from macOS — highest warn rate of the 3 OSes):** [`51955273188`](https://github.com/Jayfraggs/caliper/actions/runs/51955273188) (`mode=full`, `aa_pairs=200`, `noisy_neighbour_pairs=75`, post-Option-1 deadband & Option-C instantaneous `cpu_utilization_pct` contention guard, `inconclusive_or_flagged_must_exceed_quiet_aa` enforced)
  - Linux: **PASS** — `aa_no_budget` warn `0/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `0/200`
  - macOS: **PASS** — `aa_no_budget` warn `14/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `1/200`
  - Windows: **PASS** — `aa_no_budget` warn `2/200` (strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` fail `0/75` (Wilson hi `0.0487`), `noisy_neighbour` inc/warn `75/75` (`INCONCLUSIVE`) vs quiet A/A `0/200`

## Mechanical Comparison (`comparison.json`: BEFORE-1 → AFTER-1)

| Transition | Count |
|---|---:|
| `green->green` | 782 |
| `red->green` | **103** |
| `green->red` | **0** |
| `expected-unsupported->expected-unsupported` | 21 |
| `not-applicable->not-applicable` | 427 |

## Gate Verification

Verified **13/13 rules PASSED (`ok: true`, `failures: []`)** with both system `python3` (no PyYAML) and `.venv/bin/python`:
`1:integrity`, `2:completeness`, `3:zero_red`, `4:repetition`, `5:requirement_coverage`, `6:surface_coverage`, `7:sabotage`, `8:statistics`, `9:before_after_consistency`, `10:provenance`, `11:freshness`, `12:privacy`, `13:honesty_page`.
