"""X4 G-9: Fresh-user conditions (empty/RO HOME, minimal/long PATH, env quirks) (F3, F4)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3", "F4")
def test_empty_and_readonly_home_and_non_ascii_env(tmp_path: Path) -> None:
    empty_home = tmp_path / "empty_home"
    empty_home.mkdir()
    proj = tmp_path / "proj"
    proj.mkdir()

    env = {
        "HOME": str(empty_home),
        "USERPROFILE": str(empty_home),
        "XDG_CONFIG_HOME": str(empty_home / "xdg"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "CALIPER_LOG_LEVEL": "DEBUG",
        "PROOF_NON_ASCII_ENV": "héllo_世界",
    }
    r1 = run_caliper(["--project", str(proj), "init", "--json"], cwd=proj, env=env)
    assert r1.exit_code == 0, r1.combined
    r2 = run_caliper(["--project", str(proj), "doctor", "--json"], cwd=proj, env=env)
    assert r2.exit_code == 0, r2.combined

    # Read-only HOME (when non-root POSIX)
    if sys.platform != "win32" and (not hasattr(os, "geteuid") or os.geteuid() != 0):
        os.chmod(empty_home, 0o555)
        try:
            r_ro = run_caliper(["--project", str(proj), "validate", "--json"], cwd=proj, env=env)
            assert r_ro.exit_code == 0, f"Read-only HOME broke validate: {r_ro.combined}"
        finally:
            os.chmod(empty_home, 0o755)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_minimal_and_very_long_path(tmp_path: Path) -> None:
    # Minimal PATH containing only the interpreter dir
    min_path = str(Path(sys.executable).parent)
    r_min = run_caliper(["--version"], cwd=tmp_path, env={"PATH": min_path}, parse_json=False)
    assert r_min.exit_code == 0, r_min.combined

    # Very long PATH (>4KB of dummy entries)
    sep = ";" if sys.platform == "win32" else ":"
    dummies = [str(tmp_path / f"dummy_dir_{i:03d}") for i in range(120)]
    long_path = sep.join([min_path, *dummies])
    r_long = run_caliper(["--version"], cwd=tmp_path, env={"PATH": long_path}, parse_json=False)
    assert r_long.exit_code == 0, r_long.combined
