# Go Ecosystem Guide (L3)

Tool version observed on **2026-12-21** (`Linux devbox 6.18.65 x86_64`): `go1.24.3 linux/amd64`.

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `go-test-bench` | Benchmark | `testing.B` | Verified (`go1.24.3`) | Uses `-json` stream + text fallback; `-benchmem` allocation metrics |
| `go-pprof` | Profiler | `cpu`, `memory`, `allocation` | Verified (`go1.24.3`) | Parses `go tool pprof -top` text output (no protobuf dep) |

## Caveats

- Each `-count` repetition produces **one** sample because Go chooses `b.N` and calibrates internally. Explicit warmup iterations are unsupported.
- `bytes_per_op` and `allocs_per_op` are collected directly from `-benchmem` when present.
- Go CPU profiling samples at 100 Hz by default; memory profiling samples every 512 KiB of allocations by default.
