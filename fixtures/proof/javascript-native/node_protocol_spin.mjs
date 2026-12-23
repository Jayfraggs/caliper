import { performance } from "node:perf_hooks";

const warmup = Number(process.env.CALIPER_WARMUP || "2");
const iterations = Number(process.env.CALIPER_ITERATIONS || "5");
const spinMs = Number(process.env.CALIPER_PROOF_SPIN_MS || "5");

function spin(durationMs) {
  const deadline = performance.now() + durationMs;
  let acc = 0;
  for (;;) {
    const now = performance.now();
    acc = (acc + Math.floor(now * 1000)) | 0;
    if (now >= deadline) break;
  }
  return acc;
}

let sink = 0;
for (let i = 0; i < warmup; i++) {
  sink ^= spin(spinMs);
}
const samples = [];
for (let i = 0; i < iterations; i++) {
  const t0 = performance.now();
  sink ^= spin(spinMs);
  samples.push(performance.now() - t0);
}
console.log(
  JSON.stringify({
    caliper_protocol: 1,
    metric: "wall_time_ms",
    unit: "ms",
    samples,
    sink,
  }),
);
