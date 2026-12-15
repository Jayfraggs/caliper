# I/O and Network Profiling

Use when wall time greatly exceeds CPU time, requests are slow, or the program makes many calls to disks, services, or databases. Covers round trips, latency, serialization, connection handling, batching, compression, and caching opportunities. Database specifics are in [database](database.md).

## 1. Confirm it is waiting

Wall time much larger than CPU time, low CPU utilization, or threads blocked in reads, writes, or network calls. Distributed traces or per-call timers show where the waiting is.

## 2. Measure the right things

| Measure | How |
|---|---|
| Time per outbound call and call count per operation | Tracing (OpenTelemetry), client-side timers, HTTP client hooks, proxy logs |
| Time breakdown of a request: DNS, connect, TLS, wait for first byte, transfer | Browser DevTools network panel, `curl -w` timing variables, client library timing events |
| Disk throughput and latency | `iostat`, `pidstat -d`, `strace -c`/`perf trace`, platform tools; per-file operation counts |
| Payload sizes and compression ratio | Response sizes, serialization benchmarks |
| Connection behavior: new versus reused connections, pool wait time | Pool metrics, `ss`/`netstat` counts, client logs |
| Server-side time versus network time | Server timing headers or spans versus client-measured time |

## 3. Common causes, in order of how often they matter

1. **Too many round trips.** Calls inside loops (N+1), chatty protocols, sequential calls that could be concurrent or batched.
2. **Waterfalls.** Dependent calls that could start earlier or run in parallel.
3. **No connection reuse.** New TCP/TLS handshake per request; missing keep-alive or pooling; pool too small (waiting) or too large (overloads the server).
4. **Large payloads.** Over-fetching, uncompressed bodies, verbose formats; no pagination.
5. **Serialization cost.** CPU time in encode/decode, large temporary buffers; see [patterns/data-processing](../patterns/data-processing.md).
6. **Unbuffered or tiny disk I/O.** Many small reads or writes, per-line flushes, synchronous fsync in hot paths.
7. **Missing or ineffective caching.** Repeated fetches of unchanging data; see [patterns/caching](../patterns/caching.md).
8. **No timeouts, retries, or backpressure.** Slow dependencies stall everything; retry storms amplify load.
9. **Geography and topology.** Cross-region calls, extra hops.

## 4. Procedure

1. Count calls per operation and time each. Tally by destination.
2. Identify the largest total waiting time and the largest call count.
3. Choose the cheapest structural fix: remove calls, batch calls, parallelize independent calls (an AMBER concurrency change if it alters architecture), reuse connections, paginate, compress, cache.
4. Validate: results identical, errors still handled, rate limits and ordering respected, partial-failure behavior unchanged.
5. Re-measure end-to-end latency (p50, p95, p99) and call counts; confirm under realistic concurrency, since sequential success can hide pool exhaustion.

## 5. Pitfalls

- Measuring on localhost or a fast LAN and concluding the network is irrelevant.
- Parallelizing calls to a dependency that cannot take the extra load; rate limits and pool sizing matter.
- Compression trading CPU for bandwidth when CPU is the scarce resource.
- Caching responses without a complete key or a staleness policy.
- Optimizing the median while the tail (p99) dominates user experience.
- Sending real traffic to third-party or paid APIs during benchmarking; use mocks, recorded fixtures, or sandboxes.

## 6. Safety

Do not generate load against shared services, third-party APIs, or production without approval (RED for production). Measure with representative but synthetic or sanitized data.
