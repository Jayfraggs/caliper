"""X4 Group G-3: Difficult paths, symlinks, non-ASCII HOME, and privacy (F4, F9, S10)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F4", "S10")
def test_awkward_paths_spaces_parens_quotes_non_ascii(tmp_path: Path) -> None:
    awkward = tmp_path / "my (proj) 'café' αβγ"
    awkward.mkdir()
    marker_home = tmp_path / "home_marker_λ_4419"
    marker_home.mkdir()
    env = {"HOME": str(marker_home), "USERPROFILE": str(marker_home)}

    for argv in (
        ["--project", str(awkward), "init", "--json"],
        ["--project", str(awkward), "inspect", "--json"],
        ["--project", str(awkward), "validate", "--json"],
        ["--project", str(awkward), "doctor", "--json"],
    ):
        r = run_caliper(argv, cwd=awkward, env=env)
        assert r.exit_code == 0, f"{argv} failed: {r.combined}"
        assert "Traceback" not in r.combined, r.combined
        assert "home_marker_λ_4419" not in r.stdout, f"HOME leaked in {argv}"

    for p in (awkward / ".caliper").rglob("*"):
        if p.is_file():
            txt = p.read_text(encoding="utf-8", errors="replace")
            assert "home_marker_λ_4419" not in txt, f"HOME leaked in {p}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F4")
def test_symlinked_project_dir_works(tmp_path: Path) -> None:
    real = tmp_path / "real_proj"
    real.mkdir()
    link = tmp_path / "link_proj"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        # Windows without Developer Mode / symlink privilege: verify real path works
        r = run_caliper(["--project", str(real), "init", "--json"], cwd=real)
        assert r.exit_code == 0, r.combined
        return

    r = run_caliper(["--project", str(link), "init", "--json"], cwd=link)
    assert r.exit_code == 0, r.combined
    r2 = run_caliper(["--project", str(link), "validate", "--json"], cwd=link)
    assert r2.exit_code == 0, r2.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F4")
def test_read_only_parent_returns_clear_error_without_traceback(tmp_path: Path) -> None:
    ro = tmp_path / "readonly_parent"
    ro.mkdir()
    os.chmod(ro, 0o555)
    try:
        # Skip strict failure expectation when running as root (Linux root bypasses 0555)
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            r = run_caliper(["--project", str(ro), "init", "--json"], cwd=tmp_path)
            assert "Traceback" not in r.combined
            return
        if sys.platform == "win32":
            r = run_caliper(["--project", str(ro), "init", "--json"], cwd=tmp_path)
            assert "Traceback" not in r.combined
            return
        r = run_caliper(["--project", str(ro), "init", "--json"], cwd=tmp_path)
        assert r.exit_code != 0, f"Expected non-zero exit on read-only parent: {r.combined}"
        assert "Traceback" not in r.combined, (
            f"Unhandled traceback on read-only parent: {r.combined}"
        )
    finally:
        os.chmod(ro, 0o755)
