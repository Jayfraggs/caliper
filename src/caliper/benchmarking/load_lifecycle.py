"""Controlled server-under-test lifecycle for HTTP load tests (G4, D-35)."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from caliper.execution.runner import _kill_process_tree


class LoadServerError(RuntimeError):
    """Raised when the server under test fails to start, conflicts on port, or dies mid-run."""

    def __init__(self, reason: str, *, kind: str) -> None:
        super().__init__(reason)
        self.kind = kind  # "port_conflict" | "startup_timeout" | "exited_early"


@dataclass(frozen=True)
class ReadyProbe:
    """HTTP GET or TCP readiness probe configuration."""

    http_url: str | None = None
    tcp_host: str = "127.0.0.1"
    tcp_port: int | None = None
    timeout_seconds: float = 15.0
    interval_seconds: float = 0.05


def _tcp_is_open(host: str, port: int, timeout: float = 0.25) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _http_is_ready(url: str, timeout: float = 0.5) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310
            return 200 <= int(resp.status) < 500
    except (urllib.error.URLError, OSError, ValueError):
        return False


def wait_for_ready(
    proc: subprocess.Popen[bytes],
    probe: ReadyProbe,
) -> None:
    """Poll until the server passes its readiness probe, exits early, or times out."""
    deadline = time.monotonic() + probe.timeout_seconds
    while time.monotonic() < deadline:
        rc = proc.poll()
        if rc is not None:
            raise LoadServerError(
                f"Server process exited early with code {rc} before becoming ready.",
                kind="exited_early",
            )
        if probe.http_url is not None and _http_is_ready(probe.http_url):
            return
        if probe.tcp_port is not None and _tcp_is_open(probe.tcp_host, probe.tcp_port):
            return
        time.sleep(probe.interval_seconds)
    raise LoadServerError(
        f"Server did not pass readiness probe within {probe.timeout_seconds:.1f}s.",
        kind="startup_timeout",
    )


def assert_server_alive(proc: subprocess.Popen[bytes]) -> None:
    """Classify a server that died mid-run as `failed` instead of valid measurements."""
    rc = proc.poll()
    if rc is not None:
        raise LoadServerError(
            f"Server process died mid-run with exit code {rc}.",
            kind="exited_early",
        )


@contextmanager
def managed_server(
    argv: Sequence[str],
    *,
    cwd: Path,
    probe: ReadyProbe,
    env: Mapping[str, str] | None = None,
) -> Generator[subprocess.Popen[bytes], None, None]:
    """Start a server subprocess (`shell=False`), wait for readiness, and tree-kill on exit."""
    if not argv:
        raise ValueError("server_command must be a non-empty argv sequence.")
    if probe.tcp_port is not None and _tcp_is_open(probe.tcp_host, probe.tcp_port):
        raise LoadServerError(
            f"Port {probe.tcp_port} on {probe.tcp_host} is already in use.",
            kind="port_conflict",
        )

    popen_env = os.environ.copy()
    if env:
        popen_env.update(env)

    creationflags = 0
    start_new_session = False
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        start_new_session = True

    proc = subprocess.Popen(
        list(argv),
        cwd=str(cwd),
        env=popen_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        start_new_session=start_new_session,
        creationflags=creationflags,
    )
    try:
        wait_for_ready(proc, probe)
        yield proc
    finally:
        _kill_process_tree(proc)
        try:
            proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2.0)
