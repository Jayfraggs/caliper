# Noise Calibration and Minimum Detectable Effect (T1)

Caliper measures empirical A/A noise and computes the **minimum detectable effect (MDE)** using the real two-sample bootstrap interval engine ([`bootstrap_worsening_interval`](../src/caliper/regression/engine.py)).

## Commands

```bash
# Preview cost estimate without running
caliper calibrate --machine --pairs 5 --dry-run

# Measure host noise with built-in stdlib reference workload
caliper calibrate --machine --pairs 5 --yes --json

# Print suggested budget YAML from latest calibration (safe: never overwrites)
caliper budget suggest --benchmark machine-reference
caliper budget suggest --benchmark machine-reference --write
```

## Machine Noise Labels

Cutoffs are documented heuristics (not universal laws):

| Label | Empirical A/A p95 `|diff|` |
|---|---|
| `quiet` | `<= 3.0%` |
| `moderate` | `<= 8.0%` |
| `noisy` | `> 8.0%` |

## Statistical Limits

- Calibration measures noise **at the time it runs** on a single environment ID; it says nothing about future noisy-neighbor load or hardware changes. Shared CI runners need their own calibration.
- Bootstrap resampling assumes **i.i.d. samples** within each run; autocorrelation widens true confidence intervals.
- [`check_budget_vs_mde`](../src/caliper/regression/calibration.py) warns when a warning/fail threshold is below the MDE, and **never alters** any regression verdict.
