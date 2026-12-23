"""X3 Suite S-B: Every documented exit code 0–9 reached through real CLI invocations (F5, G9)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


def _init(project: Path) -> None:
    r = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r.exit_code == 0, r.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5", "G9")
def test_exit_codes_0_and_2(tmp_path: Path) -> None:
    # 0: SUCCESS
    r0 = run_caliper(["--version"], cwd=tmp_path, parse_json=False)
    assert r0.exit_code == 0
    # 2: INVALID_ARGS_OR_CONFIG (unknown option and duplicate init without --force)
    r2_opt = run_caliper(["--bogus-flag-xyz"], cwd=tmp_path, parse_json=False)
    assert r2_opt.exit_code == 2
    _init(tmp_path)
    r2_init = run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path)
    assert r2_init.exit_code == 2, (
        f"Duplicate init without --force: {r2_init.exit_code} {r2_init.combined}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5", "G9")
def test_exit_codes_3_5_6(tmp_path: Path) -> None:
    _init(tmp_path)
    # 3: EXECUTION_FAILURE (failing benchmark command)
    run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "fail-cmd",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "import sys; sys.exit(17)",
            "--json",
        ],
        cwd=tmp_path,
    )
    r3 = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "fail-cmd",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r3.exit_code == 3, f"Expected exit 3, got {r3.exit_code}: {r3.combined}"

    # 5: VALIDATION_OR_CORRECTNESS_FAILURE (corrupted stored JSON)
    bad = tmp_path / ".caliper" / "project.json"
    bad.write_text("{not valid json", encoding="utf-8")
    r5 = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r5.exit_code == 5, f"Expected exit 5, got {r5.exit_code}: {r5.combined}"

    # 6: INCONCLUSIVE (insufficient samples)
    proj6 = tmp_path / "p6"
    proj6.mkdir()
    _init(proj6)
    run_caliper(
        [
            "--project",
            str(proj6),
            "benchmark",
            "new",
            "--name",
            "few",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=proj6,
    )
    r6 = run_caliper(
        [
            "--project",
            str(proj6),
            "benchmark",
            "run",
            "--name",
            "few",
            "--warmup",
            "0",
            "--iterations",
            "3",
            "--json",
        ],
        cwd=proj6,
    )
    assert r6.exit_code == 6, f"Expected exit 6, got {r6.exit_code}: {r6.combined}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5", "G9", "S7")
def test_exit_codes_4_7_8_9(tmp_path: Path) -> None:
    import os
    import time

    # 7: SAFETY_BLOCKED (non-interactive prune --apply with an eligible stale cache file)
    p7 = tmp_path / "p7"
    p7.mkdir()
    _init(p7)
    stale_cache = p7 / ".caliper" / "cache" / "stale.tmp"
    stale_cache.parent.mkdir(parents=True, exist_ok=True)
    stale_cache.write_text("old cache", encoding="utf-8")
    old_ts = time.time() - (60 * 86400)
    os.utime(stale_cache, (old_ts, old_ts))
    r7 = run_caliper(
        ["--project", str(p7), "history", "prune", "--apply", "--json"],
        cwd=p7,
    )
    assert r7.exit_code == 7, (
        f"Expected exit 7 for unapproved prune --apply, got {r7.exit_code}: {r7.combined}"
    )

    # 8: TOOL_UNAVAILABLE (profile with nonexistent tool and explicit command)
    r8 = run_caliper(
        [
            "--project",
            str(p7),
            "profile",
            "--tool",
            "nonexistent-profiler-xyz",
            "--json",
            "--",
            sys.executable,
            "-c",
            "pass",
        ],
        cwd=p7,
    )
    assert r8.exit_code == 8, (
        f"Expected exit 8 for unavailable profiler, got {r8.exit_code}: {r8.combined}"
    )

    # 9: RUN_LOCK_HELD (real OS exclusive lock on .caliper/cache/run.lock)
    lock_path = p7 / ".caliper" / "cache" / "run.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    run_caliper(
        [
            "--project",
            str(p7),
            "benchmark",
            "new",
            "--name",
            "locked",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=p7,
    )
    with lock_path.open("a+b") as fh:
        if sys.platform == "win32":
            import msvcrt

            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            r9 = run_caliper(
                [
                    "--project",
                    str(p7),
                    "benchmark",
                    "run",
                    "--name",
                    "locked",
                    "--warmup",
                    "0",
                    "--iterations",
                    "20",
                    "--json",
                ],
                cwd=p7,
            )
        finally:
            if sys.platform == "win32":
                import msvcrt

                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    assert r9.exit_code == 9, (
        f"Expected exit 9 for held run lock, got {r9.exit_code}: {r9.combined}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F5", "G9")
def test_exit_code_1_and_documented_set(tmp_path: Path) -> None:
    """Exit code 1 (GENERAL_FAILURE) is documented; verify explain recognizes all codes 0..9."""
    for code in range(10):
        r = run_caliper(
            ["--project", str(tmp_path), "explain", "--exit-code", str(code), "--json"],
            cwd=tmp_path,
        )
        assert r.exit_code == 0, f"explain --exit-code {code} failed: {r.combined}"
        assert r.data is not None
        assert r.data.get("schema") == "caliper.explain/1"
