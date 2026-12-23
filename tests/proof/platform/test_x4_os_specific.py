"""X4 Group G-10: OS-specific checks (Windows PATHEXT shims, macOS case collisions) (F3, F4)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper
from proof.helpers import mark_not_applicable


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_windows_pathext_cmd_shim_benchmark(tmp_path: Path) -> None:
    if sys.platform != "win32":
        mark_not_applicable("Windows PATHEXT .cmd shim test applies only to Windows")
        return
    shim_dir = tmp_path / "shims"
    shim_dir.mkdir()
    shim = shim_dir / "proofshim.cmd"
    shim.write_text("@echo off\r\nexit /b 0\r\n", encoding="utf-8")
    env = {"PATH": f"{shim_dir};{os.environ.get('PATH', '')}"}
    assert (
        run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path, env=env).exit_code
        == 0
    )
    r_new = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "shim-bench",
            "--command",
            "proofshim",
            "--json",
        ],
        cwd=tmp_path,
        env=env,
    )
    assert r_new.exit_code == 0, r_new.combined
    r_run = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "shim-bench",
            "--warmup",
            "0",
            "--iterations",
            "5",
            "--json",
        ],
        cwd=tmp_path,
        env=env,
    )
    assert "Traceback" not in r_run.combined, r_run.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F4")
def test_macos_case_insensitive_collision_handling(tmp_path: Path) -> None:
    if sys.platform != "darwin":
        mark_not_applicable("macOS case-insensitive filesystem test applies only to macOS")
        return
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0
    r1 = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "CaseBench",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r1.exit_code == 0, r1.combined
    r2 = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "casebench",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert "Traceback" not in r2.combined, r2.combined
