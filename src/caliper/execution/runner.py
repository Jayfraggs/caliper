"""Central subprocess execution service (spec §8b, D-13)."""

from __future__ import annotations

import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from caliper.execution.process_metrics import (
    ProcessMetrics,
    build_process_metrics_from_rusage,
    unsupported_process_metrics,
)

logger = logging.getLogger(__name__)

_SECRET_ARG_RE = re.compile(r"(?i)(--?(?:token|password|passwd|secret|api[-_]?key|auth)=)(\S+)")
_SECRET_ENV_RE = re.compile(r"(?i)^((?:.*?(?:TOKEN|PASSWORD|SECRET|API_KEY|AUTH).*?)=)(.+)$")


class ExecutionClassification(StrEnum):
    OK = "ok"
    NONZERO = "nonzero"
    TIMED_OUT = "timed_out"
    CANCELLED = "cancelled"
    NOT_FOUND = "not_found"
    PERMISSION_DENIED = "permission_denied"


class ApprovalPolicy(Protocol):
    """Protocol implemented by SafetyPolicy to authorize command execution."""

    def authorize_command(
        self,
        argv: tuple[str, ...] | list[str],
        cwd: Path,
        *,
        approval_token: str | None = None,
    ) -> None: ...


class ExecutionValidationError(ValueError):
    """Raised when CommandRunner receives invalid arguments or cwd."""


@dataclass(frozen=True)
class ExecutionResult:
    argv: tuple[str, ...]
    cwd: Path
    exit_code: int | None
    signal_num: int | None
    duration_seconds: float
    classification: ExecutionClassification
    stdout: str
    stderr: str
    stdout_bytes: int
    stderr_bytes: int
    stdout_truncated: bool
    stderr_truncated: bool
    env_keys_set: tuple[str, ...] = field(default_factory=tuple)
    process_metrics: ProcessMetrics | None = None


def redact_argv(argv: Sequence[str]) -> list[str]:
    """Redact secret-like flags or key=value pairs from argv for logging."""
    redacted: list[str] = []
    for arg in argv:
        out = _SECRET_ARG_RE.sub(r"\1<REDACTED>", arg)
        out = _SECRET_ENV_RE.sub(r"\1<REDACTED>", out)
        redacted.append(out)
    return redacted


def find_executable(name_or_path: str | Path) -> Path | None:
    """Locate an executable without calling `.resolve()` on explicit paths (master §6.1)."""
    raw = str(name_or_path)
    if not raw:
        return None
    has_sep = os.sep in raw or (os.altsep is not None and os.altsep in raw)
    if isinstance(name_or_path, Path) or has_sep:
        candidate = Path(raw)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
        if sys.platform == "win32" and not candidate.suffix:  # pragma: no cover - Windows
            for ext in os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD").split(";"):
                if ext:
                    with_ext = candidate.with_suffix(ext)
                    if with_ext.is_file() and os.access(with_ext, os.X_OK):
                        return with_ext
        return None

    found = shutil.which(raw)
    return Path(found) if found else None


def _kill_process_tree(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        return
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        proc.kill()


def spawn_managed_process(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str] | None = None,
) -> subprocess.Popen[bytes]:
    """Start a long-running child process (`shell=False`) inside its own process group."""
    popen_env = os.environ.copy()
    if env:
        popen_env.update(env)
    creationflags = 0
    start_new_session = False
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    else:
        start_new_session = True
    return subprocess.Popen(
        list(argv),
        cwd=str(cwd),
        env=popen_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        shell=False,
        start_new_session=start_new_session,
        creationflags=creationflags,
    )


def terminate_managed_process(proc: subprocess.Popen[bytes]) -> None:
    """Kill the entire process tree of a managed child process and reap it."""
    _kill_process_tree(proc)
    try:
        proc.wait(timeout=5.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=2.0)


def _read_stream_capped(
    stream: object,
    cap: int,
    chunks: list[bytes],
    total_holder: list[int],
) -> None:
    read_fn = getattr(stream, "read", None)
    if read_fn is None:
        return
    while True:
        chunk: bytes = read_fn(65536)
        if not chunk:
            break
        total_holder[0] += len(chunk)
        remaining = cap - sum(len(c) for c in chunks)
        if remaining > 0:
            chunks.append(chunk[:remaining])


class CommandRunner:
    """Single central subprocess execution service (`shell=False` always)."""

    def __init__(
        self,
        project_root: Path,
        *,
        approval_policy: ApprovalPolicy | None = None,
        allow_outside_root: bool = False,
        default_timeout_seconds: float = 300.0,
        max_output_bytes: int = 1_048_576,
    ) -> None:
        self.project_root = project_root.resolve()
        self.approval_policy = approval_policy
        self.allow_outside_root = allow_outside_root
        self.default_timeout_seconds = default_timeout_seconds
        self.max_output_bytes = max_output_bytes

    def _validate_cwd(self, cwd: Path | None) -> Path:
        target = (cwd if cwd is not None else self.project_root).resolve()
        if not target.exists() or not target.is_dir():
            raise ExecutionValidationError(f"Working directory does not exist: {target}")
        if not self.allow_outside_root:
            try:
                target.relative_to(self.project_root)
            except ValueError as exc:
                raise ExecutionValidationError(
                    f"Working directory {target} is outside project root {self.project_root}."
                ) from exc
        return target

    def run(
        self,
        argv: Sequence[str],
        *,
        cwd: Path | None = None,
        timeout_seconds: float | None = None,
        env_overrides: Mapping[str, str] | None = None,
        env_allowlist: Sequence[str] | None = None,
        approval_token: str | None = None,
        collect_process_metrics: bool = False,
    ) -> ExecutionResult:
        if isinstance(argv, (str, bytes)) or not argv:
            raise ExecutionValidationError("argv must be a non-empty sequence of strings.")
        argv_tuple = tuple(str(a) for a in argv)
        work_dir = self._validate_cwd(cwd)
        timeout = self.default_timeout_seconds if timeout_seconds is None else timeout_seconds
        if timeout <= 0:
            raise ExecutionValidationError("timeout_seconds must be positive.")

        if self.approval_policy is not None:
            self.approval_policy.authorize_command(
                argv_tuple, work_dir, approval_token=approval_token
            )

        if env_allowlist is not None:
            base_env = {k: os.environ[k] for k in env_allowlist if k in os.environ}
        else:
            base_env = dict(os.environ)

        env_keys_set: list[str] = []
        if env_overrides:
            for k, v in env_overrides.items():
                base_env[k] = v
                env_keys_set.append(k)

        popen_kwargs: dict[str, object] = {
            "cwd": work_dir,
            "env": base_env,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "shell": False,
        }
        if sys.platform == "win32":  # pragma: no cover - Windows-specific
            popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True

        start = time.perf_counter()
        try:
            proc = subprocess.Popen(list(argv_tuple), **popen_kwargs)  # type: ignore[call-overload]
        except FileNotFoundError:
            dur = time.perf_counter() - start
            return ExecutionResult(
                argv=argv_tuple,
                cwd=work_dir,
                exit_code=None,
                signal_num=None,
                duration_seconds=dur,
                classification=ExecutionClassification.NOT_FOUND,
                stdout="",
                stderr=f"Executable not found: {argv_tuple[0]}",
                stdout_bytes=0,
                stderr_bytes=0,
                stdout_truncated=False,
                stderr_truncated=False,
                env_keys_set=tuple(sorted(env_keys_set)),
            )
        except PermissionError:
            dur = time.perf_counter() - start
            return ExecutionResult(
                argv=argv_tuple,
                cwd=work_dir,
                exit_code=None,
                signal_num=None,
                duration_seconds=dur,
                classification=ExecutionClassification.PERMISSION_DENIED,
                stdout="",
                stderr=f"Permission denied: {argv_tuple[0]}",
                stdout_bytes=0,
                stderr_bytes=0,
                stdout_truncated=False,
                stderr_truncated=False,
                env_keys_set=tuple(sorted(env_keys_set)),
            )

        out_chunks: list[bytes] = []
        err_chunks: list[bytes] = []
        out_total = [0]
        err_total = [0]
        t_out = threading.Thread(
            target=_read_stream_capped,
            args=(proc.stdout, self.max_output_bytes, out_chunks, out_total),
            daemon=True,
        )
        t_err = threading.Thread(
            target=_read_stream_capped,
            args=(proc.stderr, self.max_output_bytes, err_chunks, err_total),
            daemon=True,
        )
        t_out.start()
        t_err.start()

        timed_out = False
        cancelled = False
        proc_metrics: ProcessMetrics | None = None
        rusage: object | None = None
        waited_rc: int | None = None

        if collect_process_metrics and sys.platform != "win32" and hasattr(os, "wait4"):
            deadline = start + timeout
            try:
                while True:
                    pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
                    if pid == proc.pid:
                        waited_rc = os.waitstatus_to_exitcode(status)
                        rusage = ru
                        break
                    if time.perf_counter() >= deadline:
                        timed_out = True
                        _kill_process_tree(proc)
                        _, status, ru = os.wait4(proc.pid, 0)
                        waited_rc = os.waitstatus_to_exitcode(status)
                        rusage = ru
                        break
                    time.sleep(0.001)
            except KeyboardInterrupt:
                cancelled = True
                _kill_process_tree(proc)
                _, status, ru = os.wait4(proc.pid, 0)
                waited_rc = os.waitstatus_to_exitcode(status)
                rusage = ru
            # Sync Popen's internal returncode so subsequent poll()/wait() don't error.
            proc.returncode = waited_rc
        else:
            deadline = start + timeout
            try:
                while proc.poll() is None:
                    remaining = deadline - time.perf_counter()
                    if remaining <= 0:
                        timed_out = True
                        _kill_process_tree(proc)
                        proc.wait()
                        break
                    time.sleep(min(0.001, remaining))
            except KeyboardInterrupt:
                cancelled = True
                _kill_process_tree(proc)
                proc.wait()
            if collect_process_metrics:
                if sys.platform == "win32":  # pragma: no cover - Windows CI
                    from caliper.execution.process_metrics import collect_windows_process_metrics

                    handle_val = getattr(proc, "_handle", None)
                    if handle_val is not None:
                        proc_metrics = collect_windows_process_metrics(
                            int(handle_val), time.perf_counter() - start
                        )
                    else:
                        proc_metrics = unsupported_process_metrics(
                            "Windows process handle unavailable for ctypes metrics."
                        )
                else:
                    proc_metrics = unsupported_process_metrics(
                        "Process metrics collection via wait4 is not supported on this platform."
                    )

        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)
        duration = time.perf_counter() - start

        if collect_process_metrics and rusage is not None:
            proc_metrics = build_process_metrics_from_rusage(rusage, duration)

        stdout_text = b"".join(out_chunks).decode("utf-8", errors="replace")
        stderr_text = b"".join(err_chunks).decode("utf-8", errors="replace")
        rc = waited_rc if waited_rc is not None else proc.returncode
        sig_num = -rc if rc is not None and rc < 0 else None

        if cancelled:
            classification = ExecutionClassification.CANCELLED
        elif timed_out:
            classification = ExecutionClassification.TIMED_OUT
        elif rc == 0:
            classification = ExecutionClassification.OK
        else:
            classification = ExecutionClassification.NONZERO

        logger.info(
            "exec argv=%s cwd=%s duration=%.3fs classification=%s exit=%s",
            redact_argv(argv_tuple),
            work_dir,
            duration,
            classification.value,
            rc,
        )

        return ExecutionResult(
            argv=argv_tuple,
            cwd=work_dir,
            exit_code=rc,
            signal_num=sig_num,
            duration_seconds=duration,
            classification=classification,
            stdout=stdout_text,
            stderr=stderr_text,
            stdout_bytes=out_total[0],
            stderr_bytes=err_total[0],
            stdout_truncated=out_total[0] > self.max_output_bytes,
            stderr_truncated=err_total[0] > self.max_output_bytes,
            env_keys_set=tuple(sorted(env_keys_set)),
            process_metrics=proc_metrics,
        )
