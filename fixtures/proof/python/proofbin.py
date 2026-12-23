"""Controllable Python proof fixture implementing the caliper.proof.fixture/1 contract."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

_SINK = 0


def _bump_counter(counter_file: str) -> int:
    if not counter_file:
        return 1
    p = Path(counter_file)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write("1\n")
        fh.flush()
    return sum(1 for _ in p.open("r", encoding="utf-8"))


def _spin_ms(duration_ms: float) -> int:
    deadline = time.monotonic_ns() + int(duration_ms * 1_000_000)
    acc = 0
    while True:
        now = time.monotonic_ns()
        acc = (acc + (now & 0xFFFF)) & 0x7FFFFFFF
        if now >= deadline:
            break
    return acc


def proof_hot(duration_ms: float) -> int:
    deadline = time.monotonic_ns() + int(duration_ms * 1_000_000)
    acc = 0
    while True:
        now = time.monotonic_ns()
        acc = (acc + (now & 0xFFFF)) & 0x7FFFFFFF
        if now >= deadline:
            break
    return acc


def proof_cold(duration_ms: float) -> int:
    deadline = time.monotonic_ns() + int(duration_ms * 1_000_000)
    acc = 0
    while True:
        now = time.monotonic_ns()
        acc = (acc + (now & 0xFFFF)) & 0x7FFFFFFF
        if now >= deadline:
            break
    return acc


def main() -> int:
    global _SINK
    mode = os.environ.get("CALIPER_PROOF_MODE", "spin").strip().lower()
    spin_ms = float(os.environ.get("CALIPER_PROOF_SPIN_MS", "100"))
    alloc_mb = int(os.environ.get("CALIPER_PROOF_ALLOC_MB", "64"))
    counter_file = os.environ.get("CALIPER_PROOF_COUNTER_FILE", "")
    crash_after = int(os.environ.get("CALIPER_PROOF_CRASH_AFTER", "1"))
    pids_file = os.environ.get("CALIPER_PROOF_PIDS_FILE", "") or (
        f"{counter_file}.pids" if counter_file else ""
    )

    count = _bump_counter(counter_file)

    if mode == "counter":
        return 0
    if mode == "fail":
        sys.stderr.write("caliper-proof: deliberate failure\n")
        return 1
    if mode == "crash":
        if count >= crash_after:
            raise RuntimeError(f"caliper-proof: deliberate crash at attempt {count}")
        _SINK ^= _spin_ms(spin_ms)
        return 0
    if mode == "hang":
        child = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(300)"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if pids_file:
            pf = Path(pids_file)
            pf.parent.mkdir(parents=True, exist_ok=True)
            pf.write_text(
                json.dumps({"parent_pid": os.getpid(), "grandchild_pid": child.pid}) + "\n",
                encoding="utf-8",
            )
        time.sleep(300)
        return 0
    if mode == "alloc":
        size = max(alloc_mb, 1) * 1024 * 1024
        buf = bytearray(size)
        for i in range(0, size, 4096):
            buf[i] = (i // 4096) & 0xFF
        _SINK ^= buf[0] + buf[-1]
        time.sleep(0.05)
        return 0
    if mode == "hot":
        total = max(spin_ms, 200.0)
        t0 = time.monotonic_ns()
        h = proof_hot(total * 0.8)
        t1 = time.monotonic_ns()
        c = proof_cold(total * 0.2)
        t2 = time.monotonic_ns()
        _SINK ^= h ^ c
        print(
            json.dumps(
                {
                    "hot_ms": (t1 - t0) / 1e6,
                    "cold_ms": (t2 - t1) / 1e6,
                }
            )
        )
        return 0
    # Default: spin
    _SINK ^= _spin_ms(spin_ms)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
