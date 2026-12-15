# Benchmarking (`caliper benchmark` & `caliper baseline`)

Caliper executes benchmarks through a strict, safety-checked lifecycle:

1. **Load & validate:** Load definition YAML, resolve sampling plan (`cli > definition > config > default`), capture immutable `EnvironmentRecord`.
2. **Run lock:** Acquire `.caliper/cache/run.lock` (single concurrent run by default; contending runs exit `9`). Recover any crashed `running` markers as `interrupted`.
3. **Safety & availability:** Check command against `SafetyPolicy`; probe adapter (`AdapterUnavailableError` exits `8`).
4. **Correctness gate (D-11):** Run `correctness_command` *before* measurement. Failure marks the run `correctness_failed` (exit `5`) and skips measurement.
5. **Measure & preserve:** Execute via `CommandRunner` (`shell=False`, tree-kill timeout, `KeyboardInterrupt` cleanup), compute statistics (`summarize_samples`), evaluate reliability flags, and save raw samples separately from the summary.
6. **Baselines (D-12):** `caliper baseline create RUN_ID [--replace]` creates an immutable baseline from a `completed` run.
