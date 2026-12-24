# AFTER Dataset (v2): `303009c-303009c`

- **Product commit (`A`):** `303009ca88e516c489907943e75c64572445b4c6`
- **Frozen suite commit (`proof/suite-frozen-v2`):** `303009ca88e516c489907943e75c64572445b4c6`
- **BEFORE-1 run:** [`51606419536`](https://github.com/Jayfraggs/caliper/actions/runs/51606419536) (`docs/proof/data/before-1/609559b-303009c`)
- **AFTER runs (`K = 3`, all `38/38` jobs green, SHA-256 verified):**
  - `run-1/`: [`51606424572`](https://github.com/Jayfraggs/caliper/actions/runs/51606424572) — `1,324` records (`876` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-2/`: [`51636058083`](https://github.com/Jayfraggs/caliper/actions/runs/51636058083) — `1,324` records (`876` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-3/`: [`51606434812`](https://github.com/Jayfraggs/caliper/actions/runs/51606434812) — `1,324` records (`876` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
- **Sabotage (`sabotage/`, top-level `sabotage.json` from Windows):** [`51606414479`](https://github.com/Jayfraggs/caliper/actions/runs/51606414479)
  - Linux: **41/41 caught** (`survived=0`)
  - macOS: **41/41 caught** (`survived=0`)
  - Windows: **42/42 caught** (`survived=0`)
- **Full pre-registered stats campaign (`proof-stats.yml`):** [`51636178870`](https://github.com/Jayfraggs/caliper/actions/runs/51636178870) (running on Linux, Windows, macOS)

## Mechanical Comparison (`comparison.json`: BEFORE-1 → AFTER-1)

| Transition | Count |
|---|---:|
| `green->green` | 776 |
| `red->green` | **100** |
| `green->red` | **0** |
| `expected-unsupported->expected-unsupported` | 21 |
| `not-applicable->not-applicable` | 427 |

## Known Gate Findings (Pending Stats Campaign)

Live `proof.gate --site _site --check-git --check-github-api` passes **11/13 rules**; remaining 2:
- **Rule 5 (`requirement_coverage`):** `P4` and `P6` are bundled into `test_generic_profiler_executes_and_rust_profiler_status_accurate`, so `samply`'s `expected-unsupported` classification masks the passing `P6` generic profiler check.
- **Rule 8 (`statistics`):** waiting on `proof-stats.yml` run [`51636178870`](https://github.com/Jayfraggs/caliper/actions/runs/51636178870) to produce `stats.json` (`mode=full`).
