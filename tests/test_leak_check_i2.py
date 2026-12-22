"""Tests for I2: memory growth check estimator, plateau/sawtooth rules, and Linux RSS sampler."""

from __future__ import annotations

import os
import sys

import pytest

from caliper.analysis import (
    analyze_memory_series,
    render_sparkline,
    sample_pid_rss_bytes,
    theil_sen_slope,
)


def test_linear_leak_and_sawtooth_detected() -> None:
    ts = [float(i) for i in range(25)]
    # 10 KiB/s linear leak
    leak = [10_000_000 + i * 10_240 for i in range(25)]
    res = analyze_memory_series(ts, leak, min_growth_bytes_per_sec=1024.0)
    assert res["status"] == "growth_detected"
    assert res["slope_bytes_per_sec"] == pytest.approx(10_240.0, rel=0.05)
    assert len(res["sparkline"]) == 25

    # Leak + GC sawtooth overlay
    saw = [10_000_000 + i * 10_240 + (20_000 if i % 2 == 0 else 0) for i in range(25)]
    res_saw = analyze_memory_series(ts, saw, min_growth_bytes_per_sec=1024.0)
    assert res_saw["status"] == "growth_detected"


def test_flat_plateau_and_inconclusive() -> None:
    ts = [float(i) for i in range(25)]
    # Flat with small noise -> never says "no leak"
    flat = [10_000_000 + (512 if i % 2 == 0 else -512) for i in range(25)]
    res_flat = analyze_memory_series(ts, flat, min_growth_bytes_per_sec=1024.0)
    assert res_flat["status"] == "no_sustained_growth_observed"
    assert "no leak" not in res_flat["status"]

    # Initial growth then plateau
    plateau = [10_000_000 + min(i, 12) * 20_000 for i in range(25)]
    res_plat = analyze_memory_series(ts, plateau, min_growth_bytes_per_sec=1024.0)
    assert res_plat["status"] == "no_sustained_growth_observed"
    assert res_plat["plateau_detected"] is True

    # Too few samples -> inconclusive
    short = analyze_memory_series([0.0, 1.0, 2.0], [100, 200, 300])
    assert short["status"] == "inconclusive"


def test_theil_sen_and_sparkline_and_linux_proc() -> None:
    assert theil_sen_slope([0.0, 1.0, 2.0], [10.0, 15.0, 20.0]) == pytest.approx(5.0)
    assert render_sparkline([1, 2, 3, 4]) != ""
    if sys.platform.startswith("linux"):
        rss = sample_pid_rss_bytes(os.getpid())
        assert rss is not None and rss > 0
