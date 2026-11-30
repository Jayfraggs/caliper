# Example: AI Inference with Poor GPU Utilization

Scenario: an inference service shows low GPU utilization and modest throughput. This is a **structure demonstration**: no GPU was used to produce it, so numbers are placeholders. It follows [profiling/gpu](../profiling/gpu.md) and stays within the tier rules for precision changes.

## 1. Inspect and classify

Record hardware, driver, framework and library versions, model, input shapes, and current batch size. Domains: GPU, data pipeline, scalability. Metrics: throughput, latency percentiles (p50, p95, p99), peak VRAM, GPU utilization. Requirement: ask for the latency target for online requests.

## 2. Baseline

Measure steady state after warm-up. Synchronize the device before reading timers (device work is asynchronous), or use device event timers. Record throughput, latency distribution, and peak allocated and reserved VRAM at the current batch size. Keep raw results.

## 3. Profile (timeline first)

Capture a short timeline of a few steady-state iterations with the system timeline profiler or the framework profiler. Questions in order:

1. **Gaps between kernels?** If the GPU waits, the host is the bottleneck: look at preprocessing, tokenization, data loading, Python overhead, and synchronization calls.
2. **Copies?** Many small or synchronous host-device transfers, or transfers inside the loop (for example reading values back to the host each step).
3. **Kernel time?** Dominant kernels and whether they are memory-bound or compute-bound (per-kernel profiler only for the top kernels).
4. **Launch overhead?** Many tiny kernels.
5. **Batching?** Requests handled one at a time.

Finding (to be filled from the real capture): `<measured>` percent idle time between kernels, `<measured>` copy time, dominant bottleneck `<class>`.

## 4. Prioritized options

| Option | Expected effect | Tier |
|---|---|---|
| Move preprocessing off the critical path or overlap it with compute | Removes GPU idle time | GREEN if local and behavior-preserving; AMBER if it adds threads or processes |
| Remove needless host-device copies or synchronization points | Removes stalls | GREEN |
| Use pinned memory and asynchronous copies | Overlaps transfer and compute | GREEN to AMBER depending on scope |
| Dynamic batching with a latency budget | Higher throughput, higher latency | AMBER (behavior and latency change) |
| Increase fixed batch size | Throughput up, latency and VRAM up | AMBER; **do not do blindly**: measure the throughput-latency-VRAM curve |
| Lower precision or quantization | Faster, less memory, possible accuracy loss | AMBER at minimum; needs an accuracy evaluation and approval |
| Compile or fuse kernels | Fewer launches | AMBER (build and numerics) |

## 5. The batch-size curve (instead of "just increase it")

Measure at several batch sizes: throughput, p95 and p99 latency, peak VRAM. Choose the point that meets the latency requirement with the best throughput and leaves VRAM headroom. Report the whole curve, not only the winner.

## 6. Validate

Compare model outputs before and after on a representative evaluation set with an agreed tolerance (identical for pure scheduling changes; metric-based for precision changes). Out-of-memory behavior and error handling must be unchanged. Run on the target hardware; results on other GPUs do not transfer.

## 7. Report

Throughput, latency percentiles, and VRAM before and after, with spread and sample counts; the timeline evidence; the correctness evidence; which changes needed approval and the decisions; and what is unproven (other hardware, other input shapes, real traffic patterns). Costly GPU runs and paid cloud usage need approval ([core/risk-classification](../core/risk-classification.md)).
