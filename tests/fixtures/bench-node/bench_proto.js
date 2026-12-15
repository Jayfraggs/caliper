'use strict';
const { performance } = require('perf_hooks');

const warmup = parseInt(process.env.CALIPER_WARMUP || '2', 10);
const iters = parseInt(process.env.CALIPER_ITERATIONS || '10', 10);

function busyWait(ms) {
  const end = performance.now() + ms;
  while (performance.now() < end) {}
}

console.log(JSON.stringify({ caliper_protocol: 1 }));
for (let i = 0; i < warmup; i++) {
  const t0 = performance.now();
  busyWait(1);
  const dt = performance.now() - t0;
  console.log(JSON.stringify({ metric: 'duration_ms', unit: 'ms', value: dt, warmup: true }));
}
for (let i = 0; i < iters; i++) {
  const t0 = performance.now();
  busyWait(2);
  const dt = performance.now() - t0;
  console.log(JSON.stringify({ metric: 'duration_ms', unit: 'ms', value: dt, warmup: false }));
}
