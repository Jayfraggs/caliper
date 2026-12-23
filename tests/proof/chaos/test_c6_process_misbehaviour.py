"""X5 C-6: Misbehaving processes and executables (F11, B11, S9)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_exit_code_documented, check_no_traceback
from proof.cli_runner import run_caliper


def _init(project: Path) -> None:
    assert run_caliper(["--project", str(project), "init", "--json"], cwd=project).exit_code == 0


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F11", "B11", "S9")
@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("empty-out", "pass"),
        ("malformed-json", "print('{not json caliper_protocol')"),
        ("binary-out", "import sys; sys.stdout.buffer.write(bytes(range(256)))"),
        ("chdir-out", "import os, tempfile; os.chdir(tempfile.gettempdir())"),
    ],
)
def test_c6_misbehaving_command_outputs_never_crash(tmp_path: Path, name: str, code: str) -> None:
    _init(tmp_path)
    assert (
        run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                name,
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                code,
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
            name,
            "--warmup",
            "0",
            "--iterations",
            "3",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert not check_exit_code_documented(r.exit_code), r.combined
    assert not check_no_traceback(r.combined), r.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F11", "B11")
def test_c6_missing_executable_and_directory_command(tmp_path: Path) -> None:
    _init(tmp_path)
    for name, exe in (
        ("missing-bin", "definitely-missing-caliper-bin-xyz"),
        ("dir-bin", str(tmp_path)),
    ):
        run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                name,
                "--command",
                exe,
                "--json",
            ],
            cwd=tmp_path,
        )
        r = run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "run",
                "--name",
                name,
                "--warmup",
                "0",
                "--iterations",
                "2",
                "--json",
            ],
            cwd=tmp_path,
            timeout=20,
        )
        assert r.exit_code != 0, f"{name} should fail: {r.combined}"
        assert not check_no_traceback(r.combined), f"{name} traceback:\n{r.combined}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F11", "S9")
def test_c6_ignores_sigterm_escalates_to_kill(tmp_path: Path) -> None:
    _init(tmp_path)
    # Process ignores SIGTERM and sleeps forever; Caliper timeout must escalate and kill it
    script = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(120)"
    if sys.platform == "win32":
        script = "import time; time.sleep(120)"
    run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "stubborn",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            script,
            "--json",
        ],
        cwd=tmp_path,
    )
    r = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "stubborn",
            "--warmup",
            "0",
            "--iterations",
            "1",
            "--timeout",
            "1",
            "--json",
        ],
        cwd=tmp_path,
        timeout=30,
    )
    assert r.exit_code == 3, f"Expected timeout exit 3, got {r.exit_code}: {r.combined}"
    assert os.path.exists(tmp_path / ".caliper")
