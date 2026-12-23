"""Black-box CLI runner helper for proof tests (argv lists only, never shell strings, D-51)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def find_caliper_exe() -> str:
    """Locate the installed `caliper` console script next to `sys.executable` or on PATH."""
    exe_name = "caliper.exe" if sys.platform == "win32" else "caliper"
    sibling = Path(sys.executable).parent / exe_name
    if sibling.is_file():
        return str(sibling)
    found = shutil.which("caliper")
    if found:
        return found
    raise FileNotFoundError(f"caliper console script not found next to {sys.executable} or on PATH")


@dataclass(frozen=True)
class CliResult:
    argv: tuple[str, ...]
    exit_code: int
    stdout: str
    stderr: str
    data: dict[str, Any] | None

    @property
    def combined(self) -> str:
        return f"{self.stdout}\n{self.stderr}".strip()


def run_caliper(
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: float = 180.0,
    parse_json: bool = True,
) -> CliResult:
    """Invoke the installed `caliper` console script via argv list."""
    exe = find_caliper_exe()
    argv = [exe, *args]
    run_env = dict(os.environ)
    run_env["NO_COLOR"] = "1"
    if env:
        run_env.update(env)
    proc = subprocess.run(
        argv,
        cwd=cwd,
        env=run_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    parsed: dict[str, Any] | None = None
    if parse_json and proc.stdout.strip():
        try:
            obj = json.loads(proc.stdout)
            if isinstance(obj, dict):
                parsed = obj
        except json.JSONDecodeError:
            # Handle trailing/leading log lines by checking last balanced object
            text = proc.stdout.strip()
            idx = text.find("{")
            if idx != -1:
                try:
                    obj = json.loads(text[idx:])
                    if isinstance(obj, dict):
                        parsed = obj
                except json.JSONDecodeError:
                    parsed = None
    return CliResult(
        argv=tuple(argv),
        exit_code=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        data=parsed,
    )


def snapshot_tree(root: Path) -> dict[str, bytes]:
    """Capture byte-exact snapshot of regular files under `root` (skipping `.git`)."""
    snap: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts or p.is_symlink() or not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        snap[rel] = p.read_bytes()
    return snap
