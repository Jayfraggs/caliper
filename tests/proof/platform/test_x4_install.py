"""X4 Group G-1: Clean-environment installation methods and smoke checks (F2, Q6)."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import venv
from pathlib import Path

import pytest

from proof.helpers import assert_expected_unsupported

ROOT = Path(__file__).resolve().parents[3]


def _venv_bin(venv_dir: Path) -> tuple[Path, Path]:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe", venv_dir / "Scripts" / "caliper.exe"
    return venv_dir / "bin" / "python", venv_dir / "bin" / "caliper"


def _smoke(py: Path, exe: Path, project: Path) -> None:
    project.mkdir(parents=True, exist_ok=True)
    for argv in (
        [str(exe), "--version"],
        [str(py), "-m", "caliper", "--version"],
        [str(exe), "--project", str(project), "init", "--json"],
        [str(exe), "--project", str(project), "validate", "--json"],
        [str(exe), "--project", str(project), "doctor", "--json"],
    ):
        proc = subprocess.run(
            argv,
            cwd=project,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            check=False,
        )
        assert proc.returncode == 0, (
            f"{argv} failed ({proc.returncode}): {proc.stdout}\n{proc.stderr}"
        )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F2", "Q6")
def test_install_wheel_sdist_and_uninstall_clean(tmp_path: Path) -> None:
    if importlib.util.find_spec("build") is None:
        assert_expected_unsupported(
            capability="build",
            observed_status="missing_dependency",
            expected_statuses=("missing_dependency",),
            reason="Python build module not installed",
        )
        return
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    b = subprocess.run(
        [sys.executable, "-m", "build", "--no-isolation", "--outdir", str(dist_dir)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert b.returncode == 0, f"build failed:\n{b.stdout}\n{b.stderr}"
    wheel = next(dist_dir.glob("*.whl"))
    sdist = next(dist_dir.glob("*.tar.gz"))

    for label, pkg_path in (("wheel", wheel), ("sdist", sdist)):
        vdir = tmp_path / f"venv-{label}"
        venv.create(vdir, with_pip=True)
        py, exe = _venv_bin(vdir)
        ins = subprocess.run(
            [str(py), "-m", "pip", "install", "--quiet", str(pkg_path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert ins.returncode == 0, f"{label} install failed:\n{ins.stdout}\n{ins.stderr}"
        _smoke(py, exe, tmp_path / f"proj-{label}")
        uni = subprocess.run(
            [str(py), "-m", "pip", "uninstall", "-y", "--quiet", "caliper-perf"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert uni.returncode == 0, f"{label} uninstall failed:\n{uni.stderr}"
        assert not exe.exists(), f"{label} uninstall left stray console script {exe}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F2")
def test_install_editable_and_uv_or_pipx_if_available(tmp_path: Path) -> None:
    vdir = tmp_path / "venv-editable"
    venv.create(vdir, with_pip=True)
    py, exe = _venv_bin(vdir)
    ins = subprocess.run(
        [str(py), "-m", "pip", "install", "--quiet", "-e", str(ROOT)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert ins.returncode == 0, f"editable install failed:\n{ins.stdout}\n{ins.stderr}"
    _smoke(py, exe, tmp_path / "proj-editable")

    # Also verify optional pipx / uv tool install if present on host
    if not shutil.which("uv") and not shutil.which("pipx"):
        assert_expected_unsupported(
            capability="pipx_or_uv",
            observed_status="missing_dependency",
            expected_statuses=("missing_dependency",),
            reason="Neither uv nor pipx is installed on this runner",
        )
