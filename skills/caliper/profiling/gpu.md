# GPU and Accelerator Profiling

Use for AI/ML training or inference, graphics, and other accelerated workloads where GPU utilization, transfers, kernel execution, batching, or memory are in question. Do not apply CPU assumptions: GPU work is asynchronous, so naive timers lie.

## 1. Measure correctly

- GPU launches return before the work finishes. Synchronize (for example `torch.cuda.synchronize()` in PyTorch) or use device events before reading a timer. Use framework event timers where available.
- Separate warm-up (library initialization, autotuning, cache population, compilation) from steady-state measurement.
- Fix the input shapes and batch sizes; varying shapes trigger recompilation or re-tuning in some stacks.
- Report throughput, latency (including p95/p99 for serving), and memory together. Improving one often costs another.

## 2. Tools by question

| Question | Tool |
|---|---|
| Is the GPU busy? Where are the idle gaps? | NVIDIA Nsight Systems (timeline of CPU, CUDA API calls, kernels, copies); `nvidia-smi` for quick utilization and memory (a coarse indicator, not proof of efficiency) |
| Why is a specific kernel slow? | NVIDIA Nsight Compute (per-kernel metrics: memory throughput, occupancy, stalls) |
| Which framework ops dominate? | Framework profilers, e.g. PyTorch profiler (CPU and GPU timeline, op summary, memory) and similar in other frameworks |
| How much VRAM, and who holds it? | Framework memory statistics (peak allocated versus reserved), `nvidia-smi`, memory snapshots |
| Non-NVIDIA hardware | Vendor tools: AMD ROCm profilers, Apple Instruments with Metal, Intel GPU profilers (for Intel XPU see the upstream Intel skills in [SOURCES-AND-INTEGRATION](../../../SOURCES-AND-INTEGRATION.md)) |

## 3. Diagnose in order

1. **Is the GPU starved?** Gaps between kernels, GPU utilization low, CPU busy: the bottleneck is the host. Look at data loading, preprocessing, Python overhead, many tiny kernels, and synchronization points.
2. **Transfers.** Host-to-device and device-to-host copies, especially synchronous ones or many small ones. Look for pinned memory, asynchronous copies overlapped with compute, keeping data on device, and avoiding needless round trips (for example `.cpu()` or `.item()` calls inside loops).
3. **Kernel efficiency.** Memory-bound versus compute-bound kernels, low occupancy, uncoalesced access, divergent branches. Check library calls and fused kernels before writing custom kernels.
4. **Launch overhead.** Many small kernels: consider fusion, compilation, graph capture (for example CUDA graphs) where applicable.
5. **Batching.** Larger batches raise throughput and often latency; they also raise VRAM. Measure the throughput-latency-VRAM curve across batch sizes; do not blindly increase batch size. For online serving consider dynamic batching with a latency budget.
6. **Memory.** Peak VRAM, fragmentation, caching allocator behavior, activation memory. Out-of-memory failures are correctness failures.
7. **Multi-GPU and communication.** Look for collective-communication time, imbalance across devices, and host-side bottlenecks.

## 4. Precision and semantic changes are not free

Lower precision (float16, bfloat16, int8), quantization, pruning, distillation, approximate attention, and compiler fusions that reorder math can change outputs. They are AMBER at minimum and need an accuracy evaluation on a representative set, a stated tolerance, and approval ([risk-classification](../core/risk-classification.md), [validation-rules](../core/validation-rules.md)). Never apply them as a silent speedup.

## 5. Procedure

1. Record hardware, driver, library, and framework versions, model, input shapes, and batch size.
2. Run a short timeline capture on a few steady-state iterations (not the whole job).
3. Classify the bottleneck (host starved, transfer, kernel, launch, batching, memory, communication).
4. Choose the least risky fix first (data pipeline, avoiding syncs, pinned/asynchronous copies, batching strategy), then framework-level options, then precision changes (AMBER).
5. Re-measure throughput, latency, and VRAM; confirm outputs within the agreed tolerance.

## 6. Safety

GPU time can be costly and shared. Ask before long runs, large sweeps, or paid cloud GPU use. Do not run on shared production inference hosts without approval.
