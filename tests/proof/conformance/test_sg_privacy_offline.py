"""X3 Suite S-G: Privacy (no leaked home/env values) and offline behaviour (S5, S10)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S10")
def test_no_marker_home_or_secret_env_leaked_in_records(tmp_path: Path) -> None:
    # Unique ASCII + non-ASCII marker home directory and secret env value
    marker_home = tmp_path / "HOME_MARKER_π_98421"
    marker_home.mkdir()
    secret_val = "CALIPER_SECRET_VALUE_ZZQ_77319"
    proj = tmp_path / "proj"
    proj.mkdir()

    env = {
        "HOME": str(marker_home),
        "USERPROFILE": str(marker_home),
        "CALIPER_PROOF_SECRET": secret_val,
    }
    for cmd in (
        ["--project", str(proj), "init", "--json"],
        ["--project", str(proj), "inspect", "--json"],
        [
            "--project",
            str(proj),
            "benchmark",
            "new",
            "--name",
            "priv",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        [
            "--project",
            str(proj),
            "benchmark",
            "run",
            "--name",
            "priv",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        ["--project", str(proj), "report", "--kind", "summary", "--json"],
    ):
        r = run_caliper(cmd, cwd=proj, env=env)
        assert r.exit_code == 0, f"{cmd} failed: {r.combined}"
        assert "HOME_MARKER_π_98421" not in r.stdout, f"Home marker leaked in stdout of {cmd}"
        assert secret_val not in r.stdout, f"Secret env leaked in stdout of {cmd}"

    # Scan every persisted file under .caliper/
    for p in (proj / ".caliper").rglob("*"):
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace")
        assert "HOME_MARKER_π_98421" not in txt, f"Home marker leaked in {p}"
        assert secret_val not in txt, f"Secret env leaked in {p}"

    # Ensure environment record only contains allowlisted env var names (empty by default)
    envs = list((proj / ".caliper" / "environments").glob("env-*.json"))
    assert envs
    for ep in envs:
        edata = json.loads(ep.read_text(encoding="utf-8"))
        assert edata.get("selected_env_vars", {}) == {}, f"Unexpected env vars stored: {edata}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S5")
def test_core_commands_make_no_network_connections(tmp_path: Path) -> None:
    guard_dir = tmp_path / "netguard"
    guard_dir.mkdir()
    guard_log = tmp_path / "net_attempts.log"
    (guard_dir / "sitecustomize.py").write_text(
        f"""
import socket
_orig_connect = socket.socket.connect
_orig_create = socket.create_connection
def _block(*args, **kwargs):
    with open({str(guard_log)!r}, "a", encoding="utf-8") as fh:
        fh.write(f"BLOCKED {{args}}\\n")
    raise OSError("Network disabled by proof S-G guard")
socket.socket.connect = _block
socket.create_connection = _block
""",
        encoding="utf-8",
    )
    proj = tmp_path / "proj"
    proj.mkdir()
    env = {"PYTHONPATH": str(guard_dir)}
    for cmd in (
        ["--project", str(proj), "init", "--json"],
        ["--project", str(proj), "inspect", "--json"],
        ["--project", str(proj), "doctor", "--json"],
        ["--project", str(proj), "status", "--json"],
        ["--project", str(proj), "validate", "--json"],
    ):
        r = run_caliper(cmd, cwd=proj, env=env)
        assert r.exit_code == 0, f"Offline command failed {cmd}: {r.combined}"
    assert not guard_log.exists(), f"Network attempt detected: {guard_log.read_text()}"
