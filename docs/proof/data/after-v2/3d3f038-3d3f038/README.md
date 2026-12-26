# AFTER Dataset (v2): `3d3f038-3d3f038`

- **Product commit (`A`):** `3d3f038a5683ec4f0961a4770578b6bd50afb628`
- **Frozen suite commit (`proof/suite-frozen-v2`):** `3d3f038a5683ec4f0961a4770578b6bd50afb628`
- **AFTER runs (`K = 3`, all green, 0 failed jobs):**
  - `run-1/`: [`51647806362`](https://github.com/Jayfraggs/caliper/actions/runs/51647806362) — `1,327` records (`879` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-2/`: [`51647810493`](https://github.com/Jayfraggs/caliper/actions/runs/51647810493) — `1,327` records (`879` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - `run-3/`: [`51647815087`](https://github.com/Jayfraggs/caliper/actions/runs/51647815087) — `1,327` records (`879` pass, `21` expected-unsupported, `427` not-applicable, `0` fail)
  - Note: the `macos-arm64--java--py3.12` cell initially failed in `Provision Java` due to a transient Adoptium API HTTP 403 outage; retried one run at a time once Adoptium recovered and all three completed green.
- **Sabotage (`sabotage/`, top-level `sabotage.json` from Windows):** [`51647797843`](https://github.com/Jayfraggs/caliper/actions/runs/51647797843)
  - Linux: **41/41 caught** (`survived=0`, `all_caught=true`)
  - macOS: **41/41 caught** (`survived=0`, `all_caught=true`)
  - Windows: **42/42 caught** (`survived=0`, `all_caught=true`)
- **BEFORE-1 run (suite `3d3f038`, product `609559b`):** [`51924554543`](https://github.com/Jayfraggs/caliper/actions/runs/51924554543) (in progress; supersedes `51647802137` which missed `macos-arm64--java--py3.12` during the Adoptium outage).
- **Stats runs:**
  - `stats/` holds `51647793744` (`3d3f038`, 100 A/A pairs, 30 noisy pairs).
  - Pooled 4-run (12 OS-runs, 1,500 A/A pairs) evidence is in [`../stats-pooled-aa-summary.json`](../stats-pooled-aa-summary.json).

## Gate Status (`proof.gate` against archived `3d3f038-3d3f038`)

Passing **8/8** runnable local rules before BEFORE-1/stats/site flags:
- `1:integrity`, `2:completeness`, `3:zero_red`, `4:repetition`, **`5:requirement_coverage`** (P4/P6 split fixed), `6:surface_coverage`, `7:sabotage`, `12:privacy`.

Remaining:
- **Rule 8 (`statistics`):** pending D-19 Linux sub-1% no-budget warning decision (`stats.json` at top level).
- **Rule 9 (`before_after_consistency`):** pending `51924554543` (`BEFORE-1` on suite `3d3f038`).
- **Rules 10, 11, 13:** require `--check-github-api`, `--check-git` (note `main` is ahead of `3d3f038`), and `--site _site`.
