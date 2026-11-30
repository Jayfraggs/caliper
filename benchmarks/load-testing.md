# Load Testing

Load tests measure how a service behaves under concurrent demand: throughput, latency distribution, errors, and saturation. They are expensive and can disrupt systems, so ask first and never target production without RED approval ([risk-classification](../core/risk-classification.md)).

## 1. When to use them

Use load tests to find capacity limits, tail-latency behavior, bottlenecks under concurrency, and regressions that single-request tests miss. Do not use them to tune code paths that a profile or microbenchmark can examine more cheaply.

## 2. Tools (choose what the project uses or what fits)

| Tool | Notes |
|---|---|
| k6 | Scripted in JavaScript; thresholds and scenarios; good for HTTP APIs and CI |
| Locust | Scripted in Python; distributed workers; good when test logic is complex |
| autocannon | Fast Node.js HTTP load generator for quick HTTP checks |
| wrk and wrk2 | C load generators; wrk2 adds constant-rate load with latency correction |
| Vegeta, hey, bombardier | Simple HTTP load generators |
| Gatling, JMeter | Established JVM-based tools with rich scenarios |

Tool availability and options evolve; check the tool's current documentation. Run the load generator on a different machine than the system under test so it does not steal its CPU.

## 3. Workload models

- **Open model:** requests arrive at a target rate regardless of responses (public services). Overload shows as growing queues and latency.
- **Closed model:** a fixed number of virtual users each wait for a response (and maybe think time) before the next request (bounded user populations). A slow server slows the arrival rate, which can hide overload.
- Match the model to reality; state it in the report.

## 4. Coordinated omission

If a generator waits for a slow response before sending the next request, it stops sampling exactly when the system is slowest and understates tail latency. Use constant-rate, open-model generation or tools that correct for it, and record latency from the **intended** send time. When comparing tools, check how each handles this.

## 5. Designing a test

1. State the question and the requirement (for example "does p99 stay under the target at the expected peak rate?").
2. Use representative traffic: endpoint mix, payload sizes, data cardinality, cache hit ratios, authentication. Fixed test data volumes comparable to real ones.
3. Use an isolated, production-like environment with the same configuration class (instance sizes, pool sizes, limits). Seed it with realistic data.
4. **Warm up** before measuring; measure steady state; also run a **ramp** to find the knee and, where relevant, a **soak** to find leaks and slow degradation.
5. Monitor the system under test: CPU, memory, GC, connection pools, queue depths, database metrics, errors. The first resource to saturate is the bottleneck ([profiling/scalability](../profiling/scalability.md)).
6. Repeat runs to check variance; keep raw results.
7. Include failure behavior: timeouts, retries, and overload responses.

## 6. Reading results

- Look at latency percentiles over time, not one aggregate; latency histograms rather than averages; error rate and throughput together.
- Find the load at which latency or errors cross the requirement: that is the capacity for that configuration.
- Identify the saturating resource, profile it with the matching module, fix, and re-run.
- Distinguish generator limits (CPU or connection limits on the load machine) from server limits.

## 7. Safety and cost

- Never run against production, shared staging that others depend on, third-party APIs, or paid services without approval. Production stress testing is RED.
- Do not use real customer data. Use synthetic or sanitized data.
- Ask before runs that are long, large, or costly (cloud instances, egress).
- Rate-limit and scope tests; have a stop condition.
- Record the test configuration and results in [benchmark-results](../templates/benchmark-results.md).
