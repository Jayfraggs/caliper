# Process Metrics for Any Command (T2)

Caliper supports opt-in OS-level resource metrics inside [`CommandRunner.run(..., collect_process_metrics=True)`](../src/caliper/execution/runner.py).

> **Honest scope (D-41):** This measures OS-level CPU time, CPU utilisation, peak RSS, and context switches for an arbitrary child process. It does **not** report per-call **allocation counts** for arbitrary commands — those come from language adapters (`go test -bench -benchmem`, JMH `-prof gc`, BenchmarkDotNet `[MemoryDiagnoser]`).

## Metrics & Platform Support

| Metric | Unit | POSIX (Linux/macOS) | Windows | Notes |
|---|---|---|---|---|
| `cpu_user_seconds` | `s` | `os.wait4` (`ru_utime`) | Unsupported (`null`) | Per-child user CPU time |
| `cpu_system_seconds` | `s` | `os.wait4` (`ru_stime`) | Unsupported (`null`) | Per-child kernel CPU time |
| `cpu_utilisation` | ratio | `(user + sys) / wall` | Unsupported (`null`) | No default regression direction |
| `peak_rss_bytes` | `bytes` | `os.wait4` (`ru_maxrss`) | Unsupported (`null`) | Normalized: Linux KiB × 1024, macOS bytes |
| `voluntary_ctx_switches` | count | `os.wait4` (`ru_nvcsw`) | Unsupported (`null`) | Voluntary yields |
| `involuntary_ctx_switches` | count | `os.wait4` (`ru_nivcsw`) | Unsupported (`null`) | Preemptions |
| `io_read_bytes` / `io_write_bytes` | `bytes` | Unavailable (`null`) | Unsupported (`null`) | Not exposed via `wait4` rusage (never reported as `0`) |

## Accounting Caveats

- **Peak RSS units:** [`normalize_ru_maxrss`](../src/caliper/execution/process_metrics.py) multiplies by `1024` on Linux/other POSIX (`ru_maxrss_kib`) and keeps bytes directly on macOS (`ru_maxrss_bytes`).
- **Peak RSS includes runtime overhead:** Shared libraries, interpreter startup, and page cache are included; RSS is **not** heap used.
- **Formatting:** Use `format_bytes_human` for human output (`KiB`/`MiB`/`GiB`); JSON stays in raw bytes.
- **Definition wiring:** Request opt-in metrics in `BenchmarkDefinition.process_metrics` (e.g., `process_metrics: ["peak_rss_bytes", "cpu_user_seconds"]`). Recorded with warmup separation via `BenchmarkExecutor`.

## Empirical Measurements (Linux devbox, Python 3.12.16)

- **Grandchild accounting (`os.wait4`):** Spawning a child that waited on a grandchild allocating `80 MiB` reported **`peak_rss_bytes = 91,226,112` (`87.00 MiB`)** — waited-for grandchildren **are** included in Linux `ru_maxrss`.
- **200-run collection overhead (`python -c pass`):**
  - `collect_process_metrics=False`: `6.763s` (`33.82 ms/run`)
  - `collect_process_metrics=True`: `5.680s` (`28.40 ms/run`)
  - Delta: `-5.41 ms/run` (within normal process-spawn jitter; negligible compared to subprocess startup).
