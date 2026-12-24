"""X4 Group G-2: Shells, non-TTY consoles, narrow widths, and legacy encoding (F3)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from proof.cli_runner import find_caliper_exe, run_caliper
from proof.helpers import mark_not_applicable


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_non_tty_no_color_dumb_term_narrow_columns(tmp_path: Path) -> None:
    env = {
        "NO_COLOR": "1",
        "TERM": "dumb",
        "COLUMNS": "40",
    }
    for argv in (
        ["--version"],
        ["--project", str(tmp_path), "init", "--json"],
        ["--project", str(tmp_path), "validate", "--json"],
        ["--project", str(tmp_path), "doctor", "--json"],
    ):
        r = run_caliper(argv, cwd=tmp_path, env=env, parse_json=("--json" in argv))
        assert r.exit_code == 0, f"{argv} failed: {r.combined}"
        if "--json" in argv:
            assert r.data is not None, f"Invalid JSON under narrow/dumb console: {r.stdout!r}"
            assert "\x1b[" not in r.stdout, f"ANSI escape leaked with NO_COLOR=1: {r.stdout!r}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_pythonutf8_zero_with_non_ascii_benchmark_name(tmp_path: Path) -> None:
    proj = tmp_path / "proj_café"
    proj.mkdir()
    env = {"PYTHONUTF8": "0", "PYTHONIOENCODING": "ascii:strict" if sys.platform != "win32" else ""}
    env = {k: v for k, v in env.items() if v}
    env["PYTHONUTF8"] = "0"

    r_init = run_caliper(["--project", str(proj), "init", "--json"], cwd=proj, env=env)
    assert r_init.exit_code == 0, r_init.combined
    r_new = run_caliper(
        [
            "--project",
            str(proj),
            "benchmark",
            "new",
            "--name",
            "bench-café",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=proj,
        env=env,
    )
    assert "UnicodeEncodeError" not in r_new.combined, r_new.combined
    assert "Traceback" not in r_new.combined, r_new.combined
    assert r_new.exit_code == 2, f"Expected exit 2 for non-ASCII name: {r_new.combined}"

    # An ASCII-named benchmark inside a non-ASCII project directory must still succeed
    r_ok = run_caliper(
        [
            "--project",
            str(proj),
            "benchmark",
            "new",
            "--name",
            "bench-ascii",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=proj,
        env=env,
    )
    assert "UnicodeEncodeError" not in r_ok.combined, r_ok.combined
    assert r_ok.exit_code == 0, r_ok.combined
    r_list = run_caliper(
        ["--project", str(proj), "benchmark", "run", "--list", "--json"], cwd=proj, env=env
    )
    assert "UnicodeEncodeError" not in r_list.combined, r_list.combined
    assert r_list.exit_code == 0, r_list.combined
    assert r_list.data is not None
    # Confirm round-trip UTF-8 JSON parse
    parsed = json.loads(r_list.stdout)
    assert isinstance(parsed, dict)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F3")
def test_shell_invocations_available_on_os(tmp_path: Path) -> None:
    exe = find_caliper_exe()
    tested: list[str] = []
    bash_exe = shutil.which("bash")
    if sys.platform == "win32" and bash_exe and "system32" in bash_exe.lower():
        git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
        bash_exe = str(git_bash) if git_bash.is_file() else None
    if bash_exe:
        p = subprocess.run(
            [bash_exe, "-c", f'"{exe}" --version'],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            env=dict(os.environ, NO_COLOR="1"),
            check=False,
        )
        assert p.returncode == 0, f"bash failed: {p.stdout}\n{p.stderr}"
        tested.append("bash")
    if sys.platform == "darwin" and shutil.which("zsh"):
        p = subprocess.run(
            ["zsh", "-c", f'"{exe}" --version'],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        assert p.returncode == 0, f"zsh failed: {p.stdout}\n{p.stderr}"
        tested.append("zsh")
    if sys.platform == "win32":
        if shutil.which("pwsh"):
            p = subprocess.run(
                ["pwsh", "-NoProfile", "-Command", f'& "{exe}" --version'],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                check=False,
            )
            assert p.returncode == 0, f"pwsh failed: {p.stdout}\n{p.stderr}"
            tested.append("pwsh")
        p_cmd = subprocess.run(
            ["cmd", "/c", str(exe), "--version"],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
        assert p_cmd.returncode == 0, f"cmd failed: {p_cmd.stdout}\n{p_cmd.stderr}"
        tested.append("cmd")
    if not tested:
        mark_not_applicable("No supported shells found on host")
