"use strict";

const Benchmark = require("benchmark");
const { performance } = require("node:perf_hooks");

const spinMs = Number(process.env.CALIPER_PROOF_SPIN_MS || "5");
let sink = 0;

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

const suite = new Benchmark.Suite();
suite
  .add("proof_spin", () => {
    sink ^= spin(spinMs);
  })
  .on("cycle", (event) => {
    console.log(String(event.target));
  })
  .on("complete", () => {
    if (sink === -1) console.log(sink);
  })
  .run({ async: false });
