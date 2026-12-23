"""X7 T3: Process-spawn audit proving read-only commands run only diagnostic probes (S1, F7)."""

from __future__ import annotations

import json
import os
import stat
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper

ROOT = Path(__file__).resolve().parents[3]

SHIM_TOOLS = (
    "node",
    "npm",
    "pnpm",
    "yarn",
    "pip",
    "cargo",
    "rustc",
    "go",
    "java",
    "javac",
    "mvn",
    "gradle",
    "dotnet",
    "gcc",
    "g++",
    "clang",
    "cmake",
    "make",
    "git",
)

# Strict allowlist of diagnostic / version probes permitted during inspect, integrations, doctor.
ALLOWED_PROBE_TOKENS = frozenset(
    {
        "--version",
        "-version",
        "-v",
        "-V",
        "version",
        "--help",
        "rev-parse",
        "status",
        "--porcelain",
        "--show-toplevel",
        "HEAD",
        "log",
        "--list-runtimes",
        "--list-sdks",
    }
)


def _create_shim_dir(shim_dir: Path, log_path: Path) -> None:
    shim_dir.mkdir(parents=True, exist_ok=True)
    for tool in SHIM_TOOLS:
        if sys.platform == "win32":
            shim = shim_dir / f"{tool}.cmd"
            shim.write_text(
                f'@echo off\r\necho {tool} %*>>"{log_path}"\r\necho {tool} 1.0.0\r\nexit /b 0\r\n',
                encoding="utf-8",
            )
        else:
            shim = shim_dir / tool
            shim.write_text(
                "#!/bin/sh\n"
                f'printf \'%s\\n\' "$(basename "$0") $*" >> "{log_path}"\n'
                f'echo "{tool} 1.0.0"\n'
                "exit 0\n",
                encoding="utf-8",
            )
            shim.chmod(shim.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _is_allowed_invocation(line: str) -> bool:
    parts = line.strip().split()
    if not parts:
        return True
    args = parts[1:]
    if not args:
        return False
    # Every invocation must contain at least one explicit diagnostic/version probe token
    # and must never invoke build/run/install/script targets.
    forbidden = {"run", "install", "exec", "test", "build", "bench", "ci", "publish", "push"}
    if any(a in forbidden for a in args):
        return False
    return any(a in ALLOWED_PROBE_TOKENS or a.startswith("--format=") for a in args)


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("S1", "F7", "F8")
def test_readonly_commands_only_spawn_diagnostic_probes(tmp_path: Path) -> None:
    shim_dir = tmp_path / "shims"
    log_path = tmp_path / "spawns.log"
    _create_shim_dir(shim_dir, log_path)
    env = {"PATH": f"{shim_dir}{os.pathsep}{os.environ.get('PATH', '')}"}

    # Audit against the 8-ecosystem monorepo fixture (contains S1 canaries & traps)
    monorepo = ROOT / "fixtures" / "proof" / "monorepo"
    assert monorepo.is_dir(), f"Missing monorepo fixture: {monorepo}"
    assert run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path).exit_code == 0

    for argv in (
        ["--project", str(monorepo), "inspect", "--json"],
        ["--project", str(monorepo), "inspect", "--deep", "--json"],
        ["--project", str(tmp_path), "integrations", "--json"],
        ["--project", str(tmp_path), "doctor", "--json"],
    ):
        r = run_caliper(argv, cwd=tmp_path, env=env)
        assert r.exit_code == 0, f"{argv} failed: {r.combined}"
        if "--json" in argv:
            assert r.data is not None, r.stdout

    # Inspect every single logged tool invocation against the probe allowlist
    if log_path.is_file():
        lines = [ln for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        bad = [ln for ln in lines if not _is_allowed_invocation(ln)]
        assert not bad, f"Disallowed non-probe tool invocations detected: {bad}"
        # Save summary for inspection
        (tmp_path / "spawn-audit.json").write_text(
            json.dumps({"total_calls": len(lines), "calls": lines}, indent=2), encoding="utf-8"
        )
