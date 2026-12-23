"""X5 C-7: Time and resource pressure (monotonic clock, alloc, many files) (F10, B12)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_no_traceback
from proof.cli_runner import run_caliper


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F10", "B12")
def test_c7_monotonic_duration_and_alloc_pressure(tmp_path: Path) -> None:
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0
    # Allocate ~16 MB and touch pages; verify monotonic_duration_seconds is finite & non-negative
    assert (
        run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                "alloc16",
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                "b = bytearray(16 * 1024 * 1024); b[::4096] = b'x' * 4096",
                "--json",
            ],
            cwd=tmp_path,
        ).exit_code
        == 0
    )
    r = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "alloc16",
            "--warmup",
            "0",
            "--iterations",
            "3",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert not check_no_traceback(r.combined), r.combined
    assert r.data is not None, r.combined
    dur = float(r.data["results"][0]["run"]["monotonic_duration_seconds"])
    assert math.isfinite(dur) and dur >= 0.0, f"Invalid monotonic_duration_seconds: {dur}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F10")
def test_c7_inspect_many_tiny_files_completes_cleanly(tmp_path: Path) -> None:
    proj = tmp_path / "many_files"
    src = proj / "src"
    src.mkdir(parents=True)
    for i in range(500):
        (src / f"mod_{i:04d}.py").write_text(f"VAL = {i}\n", encoding="utf-8")
    r = run_caliper(["--project", str(proj), "inspect", "--json"], cwd=proj, timeout=30)
    assert r.exit_code == 0, r.combined
    assert not check_no_traceback(r.combined), r.combined
    assert r.data is not None
