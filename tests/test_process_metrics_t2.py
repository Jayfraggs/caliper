"""Tests for T2: Process metrics via CommandRunner (real processes + unit normalizers)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from caliper.execution import (
    CommandRunner,
    ExecutionClassification,
    format_bytes_human,
    normalize_ru_maxrss,
)


def test_normalize_ru_maxrss_linux_kib_and_macos_bytes() -> None:
    rss_linux, src_linux = normalize_ru_maxrss(1024, platform_name="linux")
    assert rss_linux == 1024 * 1024
    assert src_linux == "ru_maxrss_kib"

    rss_mac, src_mac = normalize_ru_maxrss(1_048_576, platform_name="darwin")
    assert rss_mac == 1_048_576
    assert src_mac == "ru_maxrss_bytes"


def test_format_bytes_human() -> None:
    assert format_bytes_human(512) == "512 B"
    assert format_bytes_human(2048) == "2.00 KiB"
    assert format_bytes_human(5 * 1024 * 1024) == "5.00 MiB"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX wait4 test")
def test_real_process_allocation_cpu_sleep_and_timeout(tmp_path: Path) -> None:
    runner = CommandRunner(tmp_path)

    # 1. Known allocation (64 MiB touched bytearray)
    alloc_res = runner.run(
        [sys.executable, "-c", "b = bytearray(64 * 1024 * 1024); b[::4096] = b'x' * 16384"],
        collect_process_metrics=True,
    )
    assert alloc_res.classification == ExecutionClassification.OK
    pm = alloc_res.process_metrics
    assert pm is not None and pm.peak_rss_bytes is not None
    assert pm.peak_rss_bytes >= 64 * 1024 * 1024
    assert pm.io_read_bytes is None and "io_read_bytes" in pm.unavailable_reasons
    assert pm.io_write_bytes is None and "io_write_bytes" in pm.unavailable_reasons

    # 2. CPU-bound loop (~0.25s)
    cpu_res = runner.run(
        [
            sys.executable,
            "-c",
            "import time; t=time.monotonic()+0.25; x=0\nwhile time.monotonic()<t: x+=1",
        ],
        collect_process_metrics=True,
    )
    assert cpu_res.classification == ExecutionClassification.OK
    cpm = cpu_res.process_metrics
    assert cpm is not None
    assert cpm.cpu_user_seconds is not None and cpm.cpu_user_seconds >= 0.1
    assert cpm.cpu_utilisation is not None and cpm.cpu_utilisation >= 0.4

    # 3. Sleeping child (CPU time near zero)
    sleep_res = runner.run(
        [sys.executable, "-c", "import time; time.sleep(0.2)"],
        collect_process_metrics=True,
    )
    assert sleep_res.classification == ExecutionClassification.OK
    spm = sleep_res.process_metrics
    assert spm is not None
    assert spm.cpu_user_seconds is not None and spm.cpu_user_seconds < 0.15
    assert spm.cpu_utilisation is not None and spm.cpu_utilisation < 0.5

    # 4. Timeout still kills tree and classifies TIMED_OUT
    to_res = runner.run(
        [sys.executable, "-c", "import time; time.sleep(10)"],
        timeout_seconds=0.15,
        collect_process_metrics=True,
    )
    assert to_res.classification == ExecutionClassification.TIMED_OUT
    assert to_res.process_metrics is not None


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX wait4 test")
def test_executor_records_opt_in_process_metrics(tmp_path: Path) -> None:
    from caliper.benchmarking.executor import BenchmarkExecutor
    from caliper.benchmarking.models import BenchmarkDefinition
    from caliper.config import CaliperConfig

    (tmp_path / ".caliper").mkdir()
    defn = BenchmarkDefinition(
        name="pm-bench",
        command=[sys.executable, "-c", "pass"],
        warmup_iterations=1,
        measurement_iterations=3,
        minimum_samples=2,
        process_metrics=["peak_rss_bytes", "cpu_user_seconds"],
    )
    run = BenchmarkExecutor(tmp_path, CaliperConfig()).run_definition(defn, project_id="proj-pm")
    assert run.status.value == "completed"
    assert "peak_rss_bytes" in run.summaries
    assert run.summaries["peak_rss_bytes"].count == 3
    assert "cpu_user_seconds" in run.summaries
