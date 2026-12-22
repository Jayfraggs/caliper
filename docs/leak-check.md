# Memory Growth ("Leak") Check (I2)

> **Honest scope:** A finite observation can show sustained growth, **never** prove the absence of a leak. Caliper uses only:
> - `growth_detected`
> - `no_sustained_growth_observed`
> - `inconclusive`
>
> Never claim "no leak". Peak RSS includes allocator caching, warm-up, and fragmentation.

## Core API ([`leak_check.py`](../src/caliper/analysis/leak_check.py))

- `sample_pid_rss_bytes(pid)` — reads Linux `/proc/<pid>/statm` (no `psutil`). Returns `None` on unsupported platforms.
- `theil_sen_slope(xs, ys)` — robust median pairwise slope.
- `analyze_memory_series(timestamps_s, rss_bytes, ...)`:
  - Discards the warm-up fraction (default `0.2`).
  - Estimates Theil–Sen slope (bytes/s) and a seeded bootstrap 95% CI.
  - Smooths with a rolling minimum to avoid false alarms on GC sawtooth patterns.
  - Detects warm-up-then-plateau profiles by comparing first-half and second-half slopes.
- `render_sparkline(values)` — compact Unicode sparkline for reports.
