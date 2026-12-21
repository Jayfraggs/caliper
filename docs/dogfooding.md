# Dogfooding: Caliper Benchmarking Itself (G5)

This report records the first real self-benchmark suite for Caliper under [benchmarks/caliper-self/](../benchmarks/caliper-self/budgets.yaml), executed on **2026-12-21**.

> **Environment:** `Linux devbox 6.18.65 #1-DevBox SMP PREEMPT_DYNAMIC x86_64`, 2 vCPUs, Python `3.12.16`.
> **Precondition note:** `caliper calibrate` / `caliper budget suggest` (`T1`), native RSS capture (`T2`), native artifact-size collector (`T3`), interleaved A/B CI mode (`T4`), and hash-chain verification (`T5`) are **not yet implemented** in this repo. This G5 pass uses Caliper's shipped CLI plus tiny stdlib helper scripts (`setup_fixtures.py`, `check_artifact_sizes.py`).

## Self-Benchmark Results

| Benchmark | Run ID | Baseline ID | n | Median (ms) | Mean (ms) | Stddev (ms) | CV | Reliability Flags |
|---|---|---|---:|---:|---:|---:|---:|---|
| `self-cli-version` | `run-01a298ebf15f5d7bfd22` | `base-01a298ec2326b8d0d466` | 15 | 719.0 | 743.0 | 38.1 | 5.1% | `thermal_power_not_observable` |
| `self-cli-help` | `run-01a298ec283285425b00` | `base-01a298ec6470368628e2` | 15 | 869.8 | 894.4 | 44.2 | 4.9% | `outliers_detected`, `thermal_power_not_observable` |
| `self-inspect-fixture` | `run-01a298ec69a3602e8537` | `base-01a298ecaeb5bc644b1a` | 12 | 1270.9 | 1255.7 | 39.0 | 3.1% | `thermal_power_not_observable` |
| `self-stats-core` | `run-01a298ecb364165e1ed6` | `base-01a298ece186b168214a` | 15 | 668.3 | 706.3 | 137.3 | 19.4% | `warmup_instability`, `thermal_power_not_observable` |
| `self-store-validate` | `run-01a298ece6b66576a276` | `base-01a298ed11cb7a64594b` | 12 | 769.5 | 781.9 | 22.7 | 2.9% | `outliers_detected`, `thermal_power_not_observable` |

`p95` was honestly reported as `None` because sample counts (`12`–`15`) are below Caliper's minimum-sample threshold (`20`) for tail percentiles.

## Supplementary Diagnostics

- **Python import time (`python -X importtime -c "import caliper.cli"`):**
  - Total `caliper.cli`: **513.9 ms**
  - `caliper.benchmarking`: **308.2 ms** (**60%** of total import time)
  - `caliper.benchmarking.adapters`: **221.2 ms**
  - `caliper.benchmarking.models`: **200.1 ms**
  - `typer`: **64.8 ms**
  - `pydantic`: **45.1 ms** (`pydantic_core`: **34.8 ms**)
- **Peak RSS (`caliper inspect` on fixture monorepo):** **36.62 MiB** (`37,504 KiB`, via `resource.getrusage(resource.RUSAGE_CHILDREN)`).
- **Artifact sizes (`python -m build --no-isolation --outdir dist`):**
  - Wheel (`caliper_perf-2.0.0rc1-py3-none-any.whl`): **322,151 bytes**, **175 files** (includes bundled `caliper/_skill/` from G3).
  - Sdist (`caliper_perf-2.0.0rc1.tar.gz`): **272,538 bytes**.

## Budgets & CI Policy

Budgets live in [benchmarks/caliper-self/budgets.yaml](../benchmarks/caliper-self/budgets.yaml):

- **Timing budgets** use `max(10%, ceil(3 * CV))` headroom from the measured runs above and run as **`policy: warning`** on shared GitHub-hosted runners in [.github/workflows/self-bench.yml](../.github/workflows/self-bench.yml).
- **Artifact size budgets** use deterministic thresholds (~20% headroom: wheel `400,000 B` / `220` files, sdist `340,000 B`) and run as **`policy: fail`** because they have zero runner noise.

## What Caliper Found About Itself

1. **Real finding — eager CLI imports:** `caliper --version` takes **719 ms** median because `caliper.cli` eagerly imports `caliper.benchmarking` (308 ms) and `caliper.benchmarking.models` (200 ms) on every invocation, even for `--version` and `--help`.
   - *Status:* Documented here; **not yet fixed** in this pass to keep G5 focused on measurement and CI wiring. A lazy-import optimization pass through `caliper optimise` is the clear next win.
2. **Real finding — wheel doubled after G3 skill bundling:** Wheel grew from `158,812 B` (pre-G3) to `322,151 B` (175 files) because `skills/caliper/` is now bundled. Expected and well under 1 MiB.
3. **Store validation on 5,000 events is healthy:** `self-store-validate` runs in **769.5 ms** median (mostly CLI startup overhead!), with tight **2.9% CV**.

## UX Friction Issues Discovered

1. **`caliper benchmark validate` lacks `--file`:** Running `caliper benchmark validate --file benchmarks/caliper-self/cli-version.yaml` errors with `No such option: --file`. Users with definitions outside `.caliper/benchmarks/definitions/` have to validate via Python `load_definition()`.
2. **Venv executable discovery:** Invoking `.venv/bin/caliper benchmark --file ...` when `.venv/bin` is not on `$PATH` fails with `Executable not found: caliper` inside the child subprocess.
3. **No built-in `caliper calibrate` / `budget suggest` yet (T1):** Thresholds had to be computed manually from the JSON summary's CV.

## Not Run / Deferred

- **CI workflow execution:** `.github/workflows/self-bench.yml` is YAML-validated locally only; not pushed or run on GitHub Actions yet.
- **Optimization fix via `caliper optimise`:** Lazy-loading `caliper.benchmarking` in `caliper.cli` was identified as the #1 real finding but not modified in this pass.
- **Missing T1–T5 features:** Calibration, native peak RSS, native artifact size metric, interleaved A/B mode, and hash-chain verification are not yet present.
