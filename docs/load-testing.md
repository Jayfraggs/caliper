# HTTP Load Testing (G4)

Caliper supports a `load` benchmark category with three pure adapters: `autocannon`, `k6`, and `locust`.

> **Verification status:** None of `autocannon`, `k6`, or `locust` are installed in the default CI/dev environment. All three adapters are **fixture-tested** against representative sample outputs (`real_tool_verified: false`); real-tool execution is NOT RUN until installed locally.

## Safety Model (D-35)

HTTP load generation is the highest-risk operation in Caliper (RED tier for non-local targets). Rules enforced by `caliper.safety.load_test`:

1. **Loopback or explicit allowlist only:** Targets must resolve to `127.0.0.1`, `::1`, `localhost`, or a hostname listed in `safety.load_test_allowed_hosts`. Any other host is denied with exit code `7` (`SafetyBlockedError`). `safety.allow_production_targets` does **not** override this allowlist.
2. **Hard config caps (never trimmed):** Definitions exceeding `safety.load_test_max_duration_seconds` (`60`), `safety.load_test_max_virtual_users` (`50`), or `safety.load_test_max_request_rate` (`500`) are rejected, never silently clamped.
3. **Explicit approval required:** Non-interactive launches are denied unless an explicit scope-matched `approval_token` (`network_access:load_test:<host>`) is supplied. Interactive runs display target, duration, VUs, and rate and require confirmation.
4. **Redirect validation:** Use `check_redirect_target(initial_url, redirect_url, allowed_hosts)` to reject redirects pointing outside loopback or the allowlist.
5. **Agent rule:** AI coding agents must **not** start load tests without explicit user approval.

## Configuration Keys (Schema `1.7`)

See [configuration.md](configuration.md) for the full table:

- `safety.load_test_allowed_hosts` (default `[]`)
- `safety.load_test_max_duration_seconds` (default `60`)
- `safety.load_test_max_virtual_users` (default `50`)
- `safety.load_test_max_request_rate` (default `500`)

## Benchmark Definition Example

```yaml
schema_version: "1.0"
name: api-health-load
category: load
adapter: autocannon
command: ["autocannon", "-j", "-d", "10", "-c", "10", "http://127.0.0.1:8000/health"]
load:
  target_url: http://127.0.0.1:8000/health
  server_command: ["uvicorn", "app:app", "--host", "127.0.0.1", "--port", "8000"]
  ready_probe_url: http://127.0.0.1:8000/health
  ready_probe_tcp_port: 8000
  startup_timeout_seconds: 15
  duration_seconds: 10
  virtual_users: 10
  warmup_seconds: 2
```

For Express or Axum services, swap `server_command` (e.g., `["node", "server.js"]` or `["./target/release/server"]`) while keeping `127.0.0.1` loopback binding.

## Adapters & Load Models

| Adapter | Output Parsed | Load Model | Status |
|---|---|---|---|
| `autocannon` | `-j` / `--json` | Closed-loop | Fixture-tested, real tool NOT RUN |
| `k6` | `--summary-export` JSON | Closed-loop (VUs) or open-loop (arrival rate) | Fixture-tested, real tool NOT RUN |
| `locust` | `--headless --csv` (`*_stats.csv`) | Closed-loop | Fixture-tested, real tool NOT RUN |

For `k6` and `locust`, Caliper passes your script via `load.script` and does not translate or rewrite it.

## Metrics & Statistical Limits (D-40)

Canonical metrics emitted by all three adapters:

- `requests_per_second` (`req/s`, higher is better)
- `latency_p50_ms`, `latency_p90_ms`, `latency_p95_ms`, `latency_p99_ms` (`ms`, lower is better)
- `error_rate` (`ratio`, lower is better)
- `throughput_bytes_per_second` (`B/s`, higher is better — `autocannon` & `k6`)

Every parsed result carries `metadata.aggregate_percentiles = true` and explicit warnings:

- **One sample = one run:** Each load-test run outputs aggregate percentiles, not per-request samples. Minimum-sample rules apply to the number of runs.
- **Percentiles of percentiles:** Averaging or taking percentiles across per-run `p95`/`p99` values does **not** yield a true pooled percentile.
- **Coordination omission:** Closed-loop tools (`autocannon`, `locust`, and VU-based `k6` scripts) wait for a response before issuing the next request, which throttles load and understates tail latency under overload.

## Server Lifecycle

`caliper.benchmarking.load_lifecycle.managed_server` starts `server_command` with `shell=False`, checks for port conflicts before spawning, polls HTTP or TCP readiness probes, classifies early exits or startup timeouts as `LoadServerError`, and kills the entire process tree on exit, error, or interrupt.
