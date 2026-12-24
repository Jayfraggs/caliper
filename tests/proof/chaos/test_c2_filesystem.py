"""X5 C-2: Filesystem faults (RO dirs, stale locks, disk-full) (F6, B12, S3)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_no_traceback, check_validate_clean_or_documented
from proof.cli_runner import run_caliper
from proof.helpers import mark_not_applicable


def _init(project: Path) -> None:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "B12", "S3")
def test_c2_stale_dead_pid_lock_is_reclaimed(tmp_path: Path) -> None:
    _init(tmp_path)
    lock_path = tmp_path / ".caliper" / "cache" / "run.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    # Dead PID (no OS flock held) must be reclaimed automatically
    lock_path.write_text(json.dumps({"pid": 999999}), encoding="utf-8")
    run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "reclaim",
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
    if sys.platform == "win32":
        import subprocess

        w_script = (
            "import json, os, tempfile\n"
            "from pathlib import Path\n"
            "import caliper.storage.locking as lk\n"
            "with tempfile.TemporaryDirectory() as td:\n"
            "    lp = Path(td) / 'run.lock'\n"
            "    lp.write_text(json.dumps({'pid': 999999}), encoding='utf-8')\n"
            "    stale_id = (lp.stat().st_dev, lp.stat().st_ino)\n"
            "    orig = lk._try_lock_fd\n"
            "    def fake(fd):\n"
            "        st = os.fstat(fd)\n"
            "        if (st.st_dev, st.st_ino) == stale_id:\n"
            "            raise BlockingIOError('stale locked')\n"
            "        return orig(fd)\n"
            "    lk._try_lock_fd = fake\n"
            "    fl = lk.FileLock(lp, timeout_seconds=1.0, poll_interval=0.05)\n"
            "    with fl:\n"
            "        pass\n"
            "    print('WIN_STALE_OK')\n"
        )
        sp = subprocess.run(
            [sys.executable, "-c", w_script], capture_output=True, text=True, check=False
        )
        assert sp.returncode == 0 and "WIN_STALE_OK" in sp.stdout, f"{sp.stdout}\n{sp.stderr}"
    r = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "reclaim",
            "--warmup",
            "0",
            "--iterations",
            "2",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r.exit_code in (0, 6), f"Stale lock was not reclaimed ({r.exit_code}): {r.combined}"
    assert not check_validate_clean_or_documented(tmp_path)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "S3")
def test_c2_readonly_caliper_subdir_fails_without_traceback(tmp_path: Path) -> None:
    if sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0):
        mark_not_applicable("POSIX non-root chmod 0555 test not applicable here")
        return
    _init(tmp_path)
    runs_dir = tmp_path / ".caliper" / "benchmarks" / "definitions"
    runs_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(runs_dir, 0o555)
    try:
        r = run_caliper(
            [
                "--project",
                str(tmp_path),
                "benchmark",
                "new",
                "--name",
                "ro-fail",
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
        assert r.exit_code != 0, (
            f"Expected failure writing to read-only definitions dir: {r.combined}"
        )
        tb = check_no_traceback(r.combined)
        assert not tb, f"Unhandled traceback on read-only subdir: {r.combined}"
    finally:
        os.chmod(runs_dir, 0o755)
    assert not check_validate_clean_or_documented(tmp_path)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6")
def test_c2_disk_full_simulation_scope_note() -> None:
    mark_not_applicable(
        "Disk-full tmpfs/hdiutil mount requires privileged root setup "
        "not enabled on standard runners"
    )
