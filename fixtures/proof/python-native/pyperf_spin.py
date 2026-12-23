"""Minimal pyperf spin fixture."""

from __future__ import annotations

import os
import time

import pyperf  # type: ignore[import-untyped]


def _spin_ms(duration_ms: float) -> int:
    deadline = time.monotonic_ns() + int(duration_ms * 1_000_000)
    acc = 0
    while True:
        now = time.monotonic_ns()
        acc = (acc + (now & 0xFFFF)) & 0x7FFFFFFF
        if now >= deadline:
            break
    return acc


def main() -> None:
    spin_ms = float(os.environ.get("CALIPER_PROOF_SPIN_MS", "5"))
    runner = pyperf.Runner()
    runner.bench_func("proof_spin", _spin_ms, spin_ms)


if __name__ == "__main__":
    main()
