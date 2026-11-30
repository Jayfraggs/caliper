# Scalability Profiling

Use when performance changes with load or input size: throughput ceilings, tail latency, resource saturation, queue growth, and behavior as data or users grow. Covers vertical and horizontal scaling and efficiency. Load generation details are in [benchmarks/load-testing](../benchmarks/load-testing.md).

## 1. Two kinds of scaling questions

1. **Input scaling:** how does cost grow as the input grows (10x, 100x)? That is mostly algorithmic: see [patterns/algorithmic-complexity](../patterns/algorithmic-complexity.md). Measure at several sizes and fit the trend; a log-log plot's slope estimates the polynomial order.
2. **Load scaling:** how do latency and throughput behave as concurrent users or request rate grow? This needs load tests and resource metrics.

## 2. Metrics

- **Throughput** (requests or operations per second) and **goodput** (successful useful work).
- **Latency distribution:** p50, p95, p99, and max, plus time in queue versus time in service. Tail latency matters more than the mean for user experience and for fan-out systems.
- **Saturation signals:** CPU run-queue, memory pressure, connection pool wait, thread pool queue depth, disk queue, network drops.
- **Errors and timeouts** under load; capacity is the load level at which errors or latency exceed the requirement.
- **Resource efficiency:** cost or resource per unit of work (CPU-seconds per request, memory per connection).

## 3. Method

1. State the requirement (for example: "p99 below X at Y requests per second").
2. For each resource, apply the USE method: utilization, saturation, errors. The first resource to saturate is the bottleneck.
3. Ramp load in steps and find the knee where latency rises sharply. Latency grows non-linearly as utilization approaches saturation (queueing effects), so "70% busy" is not "30% spare".
4. Choose the load model that matches reality: **open** (arrivals independent of responses) for public services, **closed** (fixed number of users with think time) for bounded populations. Closed generators hide overload by slowing their own arrival rate.
5. Identify the bottleneck resource, then profile within it with the right module ([cpu](cpu.md), [memory](memory.md), [io-network](io-network.md), [database](database.md), [concurrency](concurrency.md)).
6. Re-run the ramp after each change.

## 4. Tail latency causes to check

GC pauses; lock convoys; queue buildup; retries and timeouts amplifying load; slow dependencies; cache stampedes after expiry; noisy neighbors; connection pool waits; head-of-line blocking; cold starts; compaction, vacuum, or batch jobs on the same host; coordinated omission in the measurement itself ([load-testing](../benchmarks/load-testing.md)).

## 5. Vertical versus horizontal

- **Vertical (bigger machine):** quick; limited by the serial fraction and hardware; check whether the workload actually uses more cores or memory.
- **Horizontal (more instances):** needs statelessness or partitioning; watch shared bottlenecks (database, cache, queue) that do not scale with the instances; verify linear-ish scaling with a test rather than assuming it.
- Scaling out to hide an inefficiency is a cost decision; show the efficiency numbers. Changes to scaling policy or infrastructure are RED ([risk-classification](../core/risk-classification.md)).

## 6. Backpressure and protection

Bounded queues, timeouts, load shedding, circuit breakers, and admission control keep a saturated system predictable. Adding or changing these alters behavior under failure: AMBER, with tests of the overload path.

## 7. Safety

Load and stress tests are expensive and can disrupt shared systems. Ask before running them; never target production without RED approval; use isolated, production-like environments and synthetic data.
