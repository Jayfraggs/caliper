# Go

Go's tooling for profiling and benchmarking is built in, which makes measurement cheap: use it. Typical wins come from reducing allocations and garbage, fixing contention, and avoiding unbounded goroutines.

## 1. Common bottlenecks

- Allocation and garbage: string concatenation in loops, `fmt.Sprintf` in hot paths, `[]byte`/`string` conversions, slices without preallocated capacity, interface boxing, escaping variables.
- Lock contention (`sync.Mutex` on hot state), channel overhead for fine-grained work, too many goroutines or unbounded fan-out.
- Reflection-heavy serialization; repeated JSON encoding and decoding.
- N+1 database calls; missing connection pool tuning; blocking I/O without timeouts.
- GC pressure from large pointer-rich heaps.

## 2. Profiling tools

| Tool | Use when |
|---|---|
| `go test -bench . -benchmem -cpuprofile cpu.out -memprofile mem.out` then `go tool pprof` | Profile a benchmark function with allocation counts |
| `net/http/pprof` or `runtime/pprof` | Profile a running service (CPU, heap, goroutine, block, mutex profiles); exposing pprof endpoints in production needs care and approval |
| `go tool trace` | Scheduler, goroutine, GC, and blocking timelines |
| `GODEBUG=gctrace=1` | GC frequency and pause overview |
| Escape analysis (`go build -gcflags=-m`) | Why a value is heap-allocated |
| Block and mutex profiles | Where goroutines wait and which locks contend (enable explicitly) |

## 3. Benchmarking tools

The standard `testing` package benchmarks (`func BenchmarkX(b *testing.B)`, `b.ReportAllocs()`, `b.ResetTimer()`), run with `-count` greater than 1 to get several samples, compared using **benchstat** (`golang.org/x/perf/cmd/benchstat`), which reports significance and spread. Prefer `-benchmem`. Keep benchmarks free of setup cost inside the timed loop.

## 4. Optimization opportunities

1. Reduce allocations: preallocate slices and maps with capacity, reuse buffers (`bytes.Buffer`, `strings.Builder`), `sync.Pool` for short-lived temporary objects (measure; pools add complexity and can hurt), avoid unnecessary conversions and interface boxing.
2. Better algorithms and data structures; avoid repeated work; batch database and network calls.
3. Concurrency: worker pools sized to the work, bounded concurrency with `errgroup` or semaphores, sharded or read-write locks only where profiles show contention, atomics for simple counters (watch false sharing). AMBER for architecture changes.
4. Serialization: faster encoders or code generation instead of reflection (dependency change: AMBER).
5. GC tuning with `GOGC` and `GOMEMLIMIT` after reducing allocation; AMBER because it trades memory for CPU and pauses.
6. Profile-guided optimization (a `default.pgo` profile supported by recent Go toolchains) can improve builds with representative profiles; AMBER (build change).

## 5. Runtime considerations

- The scheduler multiplexes goroutines over OS threads; many blocked goroutines are cheap but not free. `GOMAXPROCS` defaults to the visible core count, which in containers may exceed the CPU quota; check throttling.
- Maps are not safe for concurrent writes; slices share backing arrays, so aliasing bugs are a risk when reusing buffers.
- Escape analysis decides stack versus heap; small changes can move values between them.
- The race detector slows programs heavily and is for correctness runs only.

## 6. Common mistakes

- Benchmarks that include setup or let the compiler eliminate the work; single-run comparisons without benchstat.
- `sync.Pool` or manual pooling everywhere without measuring.
- Spawning a goroutine per tiny item with no bound.
- Tuning `GOGC` before reducing allocation.
- Returning pooled buffers that are still referenced (data corruption).

## 7. Correctness and safety

Run `go test -race` on changed concurrent code. Buffer reuse can leak data between requests or corrupt results if references escape; verify ownership. Changing map iteration or goroutine ordering can reveal hidden order assumptions. Keep context cancellation and timeout behavior intact.

## 8. Example workflow

1. Write or locate a benchmark; run `go test -bench . -benchmem -count 10` and save the output as the baseline.
2. Take CPU and memory profiles of that benchmark; open with `go tool pprof` and find the top allocators and CPU consumers.
3. Make one change (for example preallocating a slice and replacing `Sprintf` with a builder); run tests including `-race`.
4. Re-run the same benchmark command to a new file and compare with benchstat; require a statistically meaningful difference.
5. Record the result and keep the benchmark as a guard.
