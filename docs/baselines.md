# Baselines and Immutability (D-12)

Baselines are stored under `.caliper/baselines/<benchmark_name>/<baseline_id>.json` with a `current.json` pointer.

- **Qualification:** Only runs with `status: completed` and present raw sample files can become baselines.
- **Immutability:** Baselines are written with exclusive create (`x` mode) and are never overwritten or deleted.
- **Supersession:** Creating a new baseline for a benchmark that already has one requires `replace=True` (`--replace`). The new baseline records `supersedes: <old_baseline_id>`, and the old baseline remains intact.
- **Tamper detection:** Each baseline stores SHA-256 hashes of its raw sample files (`raw_hashes`), verified by `caliper validate`.
- **Informational comparison (P3):** `compare_runs` reports neutral differences, environment comparability (`identical`, `compatible`, `different`, `unknown`), definition-fingerprint match, and reliability flags without verdict words.
