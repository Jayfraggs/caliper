# Java Ecosystem Guide (L2)

Tool versions observed on **2026-12-21** (`Linux devbox 6.18.65 x86_64`): `openjdk 21.0.13.0.3`, `jfr 21.0.13.0.3`, `Apache Maven 3.9.15`, `Gradle 8.8`.

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `jmh` | Benchmark | `thrpt`, `avgt`, `sample`, `ss` | Fixture-tested, real tool NOT RUN | Direction derived from `mode`; `rawData` = iteration scores |
| `jfr` | Profiler | `cpu`, `memory`, `allocation` | Verified (`openjdk 21.0.13.0.3`) | Uses `-XX:StartFlightRecording` + `jfr print --json` |

## JMH Notes

- **Build step:** Maven shaded benchmark jar (`mvn package`) or Gradle JMH plugin (`gradle jmh`).
- **Direction & unit:** Taken from each result's `mode` (`thrpt` → `higher_is_better`; `avgt`/`sample`/`ss` → `lower_is_better`) and `primaryMetric.scoreUnit`.
- **Allocation metrics:** Run JMH with `-prof gc` to populate `gc.alloc.rate.norm` (imported as `allocation_bytes_per_op`).
- **JIT warmup:** Always keep explicit warmup iterations (`-wi`) and forks (`-f`) so tiered compilation stabilizes before measurement.

## JFR Notes

- Record with `java -XX:StartFlightRecording=filename=recording.jfr,dumponexit=true,settings=profile ...`.
- Inspect with `jfr print --json --events jdk.ExecutionSample,jdk.ObjectAllocationSample recording.jfr`.
- Events are capped at `50,000` in [`JfrAdapter`](../../src/caliper/profiling/adapters/jfr_adapter.py) with an explicit truncation warning.
