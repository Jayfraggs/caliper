# Profiling Workflow

Profiling answers one question: where does the resource (time, memory, bytes, queries) actually go? Decide the question first, then choose the tool.

## 1. Frame the question

Write one sentence: "Why does `<operation>` take `<X>` on `<input>`, and what share is attributable to what?" Include the metric (wall time, CPU time, peak RSS, p99 latency, queries per request) and the target if one exists.

## 2. Classify what the program is bound by

| Observation | Likely bound | Go to |
|---|---|---|
| CPU near 100% of one core while wall time is high | CPU, single thread | [profiling/cpu.md](../profiling/cpu.md) |
| Many cores busy but scaling is poor | Contention or serial section | [profiling/concurrency.md](../profiling/concurrency.md) |
| Wall time much greater than CPU time; low CPU | Waiting: I/O, locks, network, sleeps | [profiling/io-network.md](../profiling/io-network.md) |
| Memory grows, GC time high, allocation rate high | Memory | [profiling/memory.md](../profiling/memory.md) |
| GPU idle gaps, low utilization, host-device copies | Accelerator pipeline | [profiling/gpu.md](../profiling/gpu.md) |
| Slow only under concurrent load; tail latency | Queueing, saturation | [profiling/scalability.md](../profiling/scalability.md) |
| Slow queries or many queries per request | Database | [profiling/database.md](../profiling/database.md) |

If you cannot tell, take two cheap measurements first: total wall time and total CPU time (e.g. `time`, runtime counters). The gap between them is the off-CPU time.

## 3. Prepare a profile-worthy run

- **Representative input.** Size, shape, and distribution like real use. A tiny input hides algorithmic cost; a pathological one overstates it. Say how the input was chosen.
- **Realistic build.** Profile optimized/release builds. Keep symbols or line tables (and frame pointers where the tool needs them) so results are readable. Debug builds can invert conclusions.
- **Warm and steady.** Let caches, JITs, and pools warm up, then profile the steady state. Also profile cold start separately if startup matters.
- **Quiet machine.** Close heavy background work; note anything you could not control.
- **Low overhead.** Prefer sampling profilers first. Instrumenting profilers distort short functions.

## 4. Collect

1. Start with the cheapest tool that answers the question (a sampling profiler, a built-in counter).
2. Save the raw artifact (profile file, trace, flame graph, counter dump) and the exact command.
3. Take at least two profiles to see whether the picture is stable.
4. Do not profile everything. Narrow to the operation under study.

## 5. Interpret

- **Self time vs cumulative time.** Self time is spent in the function itself; cumulative includes callees. Optimize where self time is large, or where a cheap call is made far too often.
- **Flame graphs.** Width is share of samples. Look for wide plateaus and for unexpected frames (serialization, logging, locking, allocation) inside hot code.
- **Call counts.** A function that is fast per call but called millions of times is an algorithm or batching problem, not a micro-tuning problem.
- **Bound the prize.** For each candidate with share `p`, the maximum overall gain is `1 / (1 - p)`. Rank by `p`, evidence quality, effort, and risk.
- **Beware observer effects.** Profilers add overhead; confirm any win with an unprofiled benchmark.

## 6. Output

Produce a short finding list: top candidates with their share of the resource, the evidence (artifact and command), the confidence, and the next step. Feed it into [optimization-workflow.md](optimization-workflow.md).

## 7. Rules

- Never fabricate profiler output. If a tool was not run, write "not run" and why.
- Do not attach profilers to production processes, or run sampling at high frequency in production, without approval ([risk-classification.md](risk-classification.md)).
- Profile data can contain secrets (arguments, query text, payload fragments). Do not paste it into public places or commit it without review.
