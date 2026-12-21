# JavaScript & TypeScript Ecosystem Guide (L1)

Tool status verified on **2026-12-21** (`Linux devbox 6.18.65 x86_64`, `node v22.23.5`, `npm 12.2.2`, `pnpm 12.21.0`, `yarn 1.22.22`, `bun 1.2.14`).

## Tool Matrix

| Tool | Kind | Modes | Status | Notes |
|---|---|---|---|---|
| `node-cpuprof` (`--cpu-prof`) | Profiler | `cpu` | Verified | Built into Node.js |
| `node-heap-prof` (`--heap-prof`) | Profiler | `memory`, `allocation` | Verified | Sampling heap profiler; estimates, not exact totals |
| `benchmarkjs` | Benchmark | microbenchmark | Implemented | Existing adapter preserved |
| `node-protocol` | Benchmark | generic/tinybench | Implemented | Use Caliper JSONL stdout protocol for `tinybench` scripts |
| `vitest bench` | Benchmark | — | Unsupported | No stable machine-readable benchmark API assumed |

## Package Managers

[`detect_js_package_manager`](../../src/caliper/detection/js_tooling.py) checks `package.json`'s `packageManager` field first (`npm@`, `pnpm@`, `yarn@`, `bun@`), then lockfiles (`bun.lock`, `bun.lockb`, `pnpm-lock.yaml`, `yarn.lock`, `package-lock.json`), defaulting to `npm`.

## TypeScript Execution Order

[`detect_ts_runner`](../../src/caliper/detection/js_tooling.py) recommends runners in order without auto-installing:

1. Project's own `package.json` script
2. `tsx` (local `node_modules/.bin/tsx` or `PATH`)
3. `ts-node` (local or `PATH`)
4. Node.js native type stripping (Node `>= 22`, verified live on `node v22.23.5`)
5. `tsc` compile step followed by `node`

If none are available, it reports `missing_dependency` with an explicit install hint.

## Source-Map Caveat

For TypeScript targets, V8 `.cpuprofile` and `.heapprofile` frames reference **compiled JS** locations unless source maps are resolved separately.
