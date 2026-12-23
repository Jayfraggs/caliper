"""Minimal pytest-benchmark spin fixture."""

from __future__ import annotations

import os
import time


def _spin_ms(duration_ms: float) -> int:
    deadline = time.monotonic_ns() + int(duration_ms * 1_000_000)
    acc = 0
    while True:
        now = time.monotonic_ns()
        acc = (acc + (now & 0xFFFF)) & 0x7FFFFFFF
        if now >= deadline:
            break
    return acc


def test_proof_spin(benchmark) -> None:  # type: ignore[no-untyped-def]
    spin_ms = float(os.environ.get("CALIPER_PROOF_SPIN_MS", "5"))
    res = benchmark(_spin_ms, spin_ms)
    assert res >= 0
