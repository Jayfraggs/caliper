import fs from "node:fs";
import path from "node:path";
import { spawn } from "node:child_process";

let sink: number = 0;

function bumpCounter(counterFile: string): number {
  if (!counterFile) return 1;
  fs.mkdirSync(path.dirname(counterFile), { recursive: true });
  fs.appendFileSync(counterFile, "1\n", "utf8");
  const lines: string[] = fs.readFileSync(counterFile, "utf8").split("\n").filter(Boolean);
  return lines.length;
}

function spinMs(durationMs: number): number {
  const deadline: bigint = process.hrtime.bigint() + BigInt(Math.round(durationMs * 1e6));
  let acc: number = 0;
  for (;;) {
    const now: bigint = process.hrtime.bigint();
    acc = (acc + Number(now & 0xffffn)) & 0x7fffffff;
    if (now >= deadline) break;
  }
  return acc;
}

function proof_hot(durationMs: number): number {
  const deadline: bigint = process.hrtime.bigint() + BigInt(Math.round(durationMs * 1e6));
  let acc: number = 0;
  for (;;) {
    const now: bigint = process.hrtime.bigint();
    acc = (acc + Number(now & 0xffffn)) & 0x7fffffff;
    if (now >= deadline) break;
  }
  return acc;
}

function proof_cold(durationMs: number): number {
  const deadline: bigint = process.hrtime.bigint() + BigInt(Math.round(durationMs * 1e6));
  let acc: number = 0;
  for (;;) {
    const now: bigint = process.hrtime.bigint();
    acc = (acc + Number(now & 0xffffn)) & 0x7fffffff;
    if (now >= deadline) break;
  }
  return acc;
}

const mode: string = (process.env.CALIPER_PROOF_MODE || "spin").trim().toLowerCase();
const spinVal: number = Number(process.env.CALIPER_PROOF_SPIN_MS || "100");
const allocMb: number = Number(process.env.CALIPER_PROOF_ALLOC_MB || "64");
const counterFile: string = process.env.CALIPER_PROOF_COUNTER_FILE || "";
const crashAfter: number = Number(process.env.CALIPER_PROOF_CRASH_AFTER || "1");
const pidsFile: string =
  process.env.CALIPER_PROOF_PIDS_FILE || (counterFile ? `${counterFile}.pids` : "");

const count: number = bumpCounter(counterFile);

if (mode === "counter") {
  process.exit(0);
} else if (mode === "fail") {
  process.stderr.write("caliper-proof: deliberate failure\n");
  process.exit(1);
} else if (mode === "crash") {
  if (count >= crashAfter) {
    throw new Error(`caliper-proof: deliberate crash at attempt ${count}`);
  }
  sink ^= spinMs(spinVal);
} else if (mode === "hang") {
  const child = spawn(process.execPath, ["-e", "setTimeout(() => {}, 300000)"], {
    stdio: "ignore",
  });
  if (pidsFile) {
    fs.mkdirSync(path.dirname(pidsFile), { recursive: true });
    fs.writeFileSync(
      pidsFile,
      JSON.stringify({ parent_pid: process.pid, grandchild_pid: child.pid }) + "\n",
      "utf8",
    );
  }
  setTimeout(() => {}, 300000);
} else if (mode === "alloc") {
  const size: number = Math.max(allocMb, 1) * 1024 * 1024;
  const buf: Buffer = Buffer.allocUnsafe(size);
  for (let i = 0; i < size; i += 4096) {
    buf[i] = (i >> 12) & 0xff;
  }
  sink ^= buf[0] + buf[size - 1];
  setTimeout(() => {
    if (sink === -1) console.log(sink);
    process.exit(0);
  }, 50);
} else if (mode === "hot") {
  const total: number = Math.max(spinVal, 200);
  const t0: bigint = process.hrtime.bigint();
  const h: number = proof_hot(total * 0.8);
  const t1: bigint = process.hrtime.bigint();
  const c: number = proof_cold(total * 0.2);
  const t2: bigint = process.hrtime.bigint();
  sink ^= h ^ c;
  console.log(
    JSON.stringify({
      hot_ms: Number(t1 - t0) / 1e6,
      cold_ms: Number(t2 - t1) / 1e6,
    }),
  );
} else {
  sink ^= spinMs(spinVal);
}
if (sink === -1) console.log(sink);
