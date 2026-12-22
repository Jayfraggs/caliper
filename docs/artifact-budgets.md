# Artifact Size Budgets & Deterministic Metrics (T3)

> **Scope (D-42):** File, bundle, wheel, binary, and file-count measurements are **deterministic**. **Build time and startup time are NOT deterministic** — measure those with the normal statistical timing pipeline (`generic` adapter).

## API Summary ([`size_adapter.py`](../src/caliper/benchmarking/size_adapter.py))

- `MetricSpec.deterministic = True` marks exact, noise-free metrics (record-additive, defaults to `False`).
- `measure_artifact_glob(project_root, pattern, measures)`:
  - Rejects absolute paths, `..` traversal, symlinks escaping `project_root`, and empty globs.
  - Computes `size_bytes`, reproducible stdlib `gzip_bytes` (`compresslevel=9, mtime=0`), and `file_count`.
- `measure_deterministic_double(fn)`:
  - Measures **twice** independently. Equal results collapse to one exact sample; differing results (e.g., embedded timestamps) keep both values and emit `non_deterministic_measurement`.
- `parse_size_threshold(raw)`:
  - Accepts plain numbers or unit strings (`B`, `KiB`, `MiB`, `GiB`, `KB`, `MB`, `GB`).
- `evaluate_deterministic_comparison(...)`:
  - Applies percent and/or absolute thresholds directly with no bootstrap CI and no sample-count `INCONCLUSIVE`.
  - Still returns `INCONCLUSIVE` when `env_status == "different"` (compiler/toolchain changes legitimately alter artifact sizes).
