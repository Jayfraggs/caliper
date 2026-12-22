# Profile Diff (I1)

> **Hard rule:** Profiles are instrumented or sampled. A profile diff is **diagnostic evidence about where time or allocations moved**, never a benchmark timing comparison and never a regression verdict.

## Core API ([`profile_diff.py`](../src/caliper/analysis/profile_diff.py))

`diff_profiles(baseline, candidate, *, top=10, min_share_change_pct=0.0)` emits schema `caliper.profile-diff/1`:

- **Preconditions:** Same `tool`, same `mode`, both `parse_status="parsed"`.
- **Alignment:** Matches functions by `(name, file)` (line numbers stripped so moved lines still align). Unmatched functions appear honestly under `new` or `removed`. Duplicate keys are flagged in `warnings`.
- **Sections:** `increases`, `decreases`, `new`, `removed`, `unchanged_hot`.
- **Findings:** Structured `observed` / `inference` / `hypothesis` / `recommendation` linked to both profile IDs and `original_hashes`. Never claims a change *caused* a regression.
- **Linking:** `ProfileRecord` gains optional `related_run_id` and `related_benchmark` fields (additive, D-39).
