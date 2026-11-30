# JavaScript and TypeScript

Covers Node.js services, browser applications, and build tooling. Browser work is dominated by network, bundle size, main-thread blocking, and rendering; Node work by event-loop blocking, memory, and I/O.

## 1. Common bottlenecks

**Browser:** large or unsplit bundles, render-blocking resources, long main-thread tasks, unnecessary re-renders, layout thrash, unoptimized images and fonts, waterfalls of dependent requests, heavy third-party scripts.
**Node:** synchronous or CPU-heavy work on the event loop, JSON parse and stringify of large payloads, N+1 calls to databases or services, unbounded concurrency, memory leaks via retained closures and caches.
**Both:** accidental quadratic array operations (`includes` or spread-in-reduce inside loops), repeated work in hot paths, excessive allocation.

## 2. Profiling and measurement tools

| Area | Tool |
|---|---|
| Browser performance | Chrome DevTools Performance panel (main-thread long tasks, rendering) and Network panel; Lighthouse for synthetic audits; the `web-vitals` library for field metrics |
| Web vitals | Largest Contentful Paint (LCP), Interaction to Next Paint (INP), Cumulative Layout Shift (CLS); judge by the published "good" definitions and by your own measured baselines |
| Bundles | Bundle analyzers matching the bundler (for example `source-map-explorer`, `webpack-bundle-analyzer`, `rollup-plugin-visualizer`, esbuild metafile analysis) |
| React rendering | React DevTools Profiler (commit counts and why components rendered) |
| Node CPU | `node --cpu-prof`, `node --inspect` with DevTools, `clinic` tools, `0x` flame graphs |
| Node memory | `node --heap-prof`, heap snapshots in DevTools |
| Event loop | Event-loop delay monitoring (`perf_hooks`) |
| Microbenchmarks | `tinybench`, `mitata`, or the project's tool; end-to-end load with `autocannon` or `k6` ([benchmarks/load-testing](../benchmarks/load-testing.md)) |

## 3. Optimization opportunities

1. **Do less on the critical path:** remove unused dependencies, code-split by route, lazy-load rarely used features, defer non-critical scripts, avoid heavy libraries for small tasks (verify with the analyzer; tree-shaking depends on ESM and side-effect settings).
2. **Network:** fewer and parallel requests, caching headers, compression, HTTP caching and CDN where appropriate, preloading only the resources that matter, optimized image formats and responsive sizes, explicit image dimensions (prevents layout shift).
3. **Main thread:** break up long tasks, move heavy computation to Web Workers or worker threads, debounce expensive handlers, avoid forced synchronous layout.
4. **Rendering:** avoid unnecessary re-renders with stable references and local state; memoize only where the profiler shows cost (overusing memoization is its own cost); virtualize long lists.
5. **Server (Node):** batch and parallelize independent I/O with bounded concurrency, stream large responses, avoid synchronous APIs in request paths, cache with correct keys.
6. **Data:** use `Map` and `Set` for lookups; avoid repeated array copies; avoid spreading accumulators in loops.

## 4. Runtime considerations

- V8 compiles hot functions just-in-time; microbenchmarks need warm-up and must consume results. Shape-unstable objects and megamorphic call sites can deoptimize hot code.
- The event loop is single-threaded for JavaScript: one long task delays everything. Worker threads and child processes add parallelism with messaging costs.
- Garbage collection pauses grow with allocation churn.
- Browser measurements vary with device, network, and extensions: test on throttled, representative conditions and on real devices where possible.

## 5. Common mistakes

- Optimizing without a trace; sprinkling memoization everywhere.
- Judging only Lighthouse lab scores; field data (real users) can differ.
- Lazy-loading the main content (hurts LCP) or code-splitting so finely that request overhead dominates.
- Measuring a development build or with devtools throttling off.
- Parallelizing unbounded `Promise.all` over thousands of items and overloading a dependency.

## 6. Correctness and safety

Caching and memoization must include every input in the key and respect user and tenant isolation. Reordering or parallelizing async work can change ordering guarantees and error behavior. Changing rendering strategy (server versus client) can change SEO, accessibility, and behavior; keep accessibility and functionality intact. Do not remove security headers, validation, or sanitization for speed.

## 7. Example workflow (web regression)

1. Baseline: Lighthouse or lab metrics plus bundle size on the base commit, with the same throttling profile; record raw results.
2. Bundle analysis on the head commit to find the added weight; DevTools Performance trace to find extra rendering or long tasks.
3. Identify the cause (a new heavy dependency, a component re-rendering on every state change).
4. Targeted change: lazy-load the dependency or stabilize props/state; no unrelated edits.
5. Verify with the same tools and conditions; check that behavior and accessibility are unchanged; guard with a bundle-size budget in CI.

A worked example is in [examples/web-example](../examples/web-example.md).
