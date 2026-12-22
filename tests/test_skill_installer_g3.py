"""Tests for G3 skill installer (`caliper skill`) and wheel bundling."""

from __future__ import annotations

import json
import subprocess
import sys
import zipfile
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app
from caliper.cli.skill import SKILL_TARGETS, render_target_path
from caliper.models import ExitCode

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def test_skill_list_and_windows_path_rendering(tmp_path: Path) -> None:
    res = runner.invoke(app, ["skill", "list", "--json"])
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    assert payload["command"] == "skill.list"
    assert payload["skill"]["name"] == "caliper"
    win_path = render_target_path(SKILL_TARGETS["claude-code"], "user", tmp_path, is_windows=True)
    assert "%USERPROFILE%" in win_path
    assert "\\" in win_path


def test_skill_ambiguous_target_refused(tmp_path: Path) -> None:
    res = runner.invoke(
        app, ["--project", str(tmp_path), "skill", "install", "--agent", "antigravity"]
    )
    assert res.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)
    assert "ambiguous" in res.output.lower()


def test_skill_install_status_modified_uninstall_roundtrip(tmp_path: Path) -> None:
    dest_parent = tmp_path / "skills_home"
    dest = dest_parent / "caliper"

    # Dry run creates nothing
    dry = runner.invoke(
        app, ["skill", "install", "--path", str(dest_parent), "--dry-run", "--json"]
    )
    assert dry.exit_code == 0
    assert not dest.exists()

    # Install copy
    inst = runner.invoke(app, ["skill", "install", "--path", str(dest_parent), "--json"])
    assert inst.exit_code == 0, inst.output
    assert (dest / "SKILL.md").is_file()
    assert (dest / ".caliper-installed.json").is_file()

    # Refuse overwrite without --force
    dup = runner.invoke(app, ["skill", "install", "--path", str(dest_parent)])
    assert dup.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)

    # Status clean
    st = runner.invoke(app, ["skill", "status", "--path", str(dest_parent), "--json"])
    assert st.exit_code == 0
    assert json.loads(st.stdout)["state"] == "clean"

    # Modify file -> status detects it, uninstall refuses
    (dest / "SKILL.md").write_text("tampered\n", encoding="utf-8")
    st2 = runner.invoke(app, ["skill", "status", "--path", str(dest_parent), "--json"])
    assert json.loads(st2.stdout)["state"] == "modified_or_outdated"
    un_fail = runner.invoke(app, ["skill", "uninstall", "--path", str(dest_parent)])
    assert un_fail.exit_code == int(ExitCode.SAFETY_BLOCKED)
    assert dest.exists()

    # Force reinstall backs up old dir and clean uninstall removes it
    force_res = runner.invoke(
        app, ["skill", "install", "--path", str(dest_parent), "--force", "--json"]
    )
    assert force_res.exit_code == 0
    assert json.loads(force_res.stdout)["backup"] is not None
    un_ok = runner.invoke(app, ["skill", "uninstall", "--path", str(dest_parent), "--json"])
    assert un_ok.exit_code == 0
    assert not dest.exists()


def test_uninstall_refuses_unrecognised_directory(tmp_path: Path) -> None:
    rogue = tmp_path / "parent" / "caliper"
    rogue.mkdir(parents=True)
    (rogue / "notes.txt").write_text("keep me", encoding="utf-8")
    res = runner.invoke(app, ["skill", "uninstall", "--path", str(tmp_path / "parent")])
    assert res.exit_code == int(ExitCode.SAFETY_BLOCKED)
    assert rogue.exists()


def test_wheel_bundles_skill_files(tmp_path: Path) -> None:
    import pytest

    pytest.importorskip("build")
    proc = subprocess.run(
        [sys.executable, "-m", "build", "--wheel", "--outdir", str(tmp_path)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    wheels = list(tmp_path.glob("*.whl"))
    assert len(wheels) == 1
    with zipfile.ZipFile(wheels[0]) as zf:
        names = set(zf.namelist())
        assert "caliper/_skill/SKILL.md" in names
        assert (
            zf.read("caliper/_skill/SKILL.md")
            == (REPO_ROOT / "skills" / "caliper" / "SKILL.md").read_bytes()
        )
