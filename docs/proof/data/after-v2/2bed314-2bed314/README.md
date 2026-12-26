# AFTER Dataset (v2): `2bed314-2bed314`

- **Product commit (`A`):** `2bed314eb84032c98151d19d22be9fbf6cea3f9f`
- **Frozen suite commit (`proof/suite-frozen-v2`):** `2bed314eb84032c98151d19d22be9fbf6cea3f9f`
- **BEFORE-1 run:** [`51926331117`](https://github.com/Jayfraggs/caliper/actions/runs/51926331117) (`docs/proof/data/before-1/609559b-2bed314`) — `1,330` records (`780` pass, `102` fail, `21` expected-unsupported, `427` not-applicable)
- **AFTER runs (`K = 3`, all green, SHA-256 verified):**
  - `run-1/`: [`51926333498`](https://github.com/Jayfraggs/caliper/actions/runs/51926333498) — `1,330` records (`882` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-2/`: [`51926335937`](https://github.com/Jayfraggs/caliper/actions/runs/51926335937) — `1,330` records (`882` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-3/`: [`51926338357`](https://github.com/Jayfraggs/caliper/actions/runs/51926338357) — `1,330` records (`882` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
    - Note: `ubuntu-x64--javascript--py3.12` failed once on a transient runner environment comparability difference (`'different'`); retried via `gh run rerun --failed` and passed cleanly.
- **Sabotage (`sabotage/`, top-level `sabotage.json` from Windows):** [`51926325549`](https://github.com/Jayfraggs/caliper/actions/runs/51926325549)
  - Linux: **41/41 caught** (`survived=0`, `all_caught=true`)
  - macOS: **41/41 caught** (`survived=0`, `all_caught=true`)
  - Windows: **42/42 caught** (`survived=0`, `all_caught=true`)
- **Full pre-registered stats campaign (`stats/`, top-level `stats.json` from macOS — highest warn rate of the 3 OSes):** [`51926328337`](https://github.com/Jayfraggs/caliper/actions/runs/51926328337) (`mode=full`, `aa_pairs=200`, `noisy_neighbour_pairs=75`, post-1.0% D-19 deadband)
  - Linux: **PASS** — `aa_no_budget` warn `0/200` (`0.00%`, strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` `0/75` (Wilson hi `0.0487`)
  - macOS: **PASS** — `aa_no_budget` warn `11/200` (`5.50%`, strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` `0/75` (Wilson hi `0.0487`)
  - Windows: **PASS** — `aa_no_budget` warn `2/200` (`1.00%`, strict `0.10` met), fail `0/200`, `slowdown_1.25` `80/80`, `noisy_neighbour` `0/75` (Wilson hi `0.0487`)

## Mechanical Comparison (`comparison.json`: BEFORE-1 → AFTER-1)

| Transition | Count |
|---|---:|
| `green->green` | 780 |
| `red->green` | **102** |
| `green->red` | **0** |
| `expected-unsupported->expected-unsupported` | 21 |
| `not-applicable->not-applicable` | 427 |

## Gate Verification

`python -m proof.gate --before docs/proof/data/before-1/609559b-2bed314 --after docs/proof/data/after-v2/2bed314-2bed314 --site _site --check-git --check-github-api`:

**13/13 rules PASSED (`ok: true`, `failures: []`):**
`1:integrity`, `2:completeness`, `3:zero_red`, `4:repetition`, `5:requirement_coverage`, `6:surface_coverage`, `7:sabotage`, `8:statistics`, `9:before_after_consistency`, `10:provenance`, `11:freshness`, `12:privacy`, `13:honesty_page`.
