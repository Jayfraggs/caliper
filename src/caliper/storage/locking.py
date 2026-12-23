"""Cross-platform advisory file locking with timeout and stale-lock detection (stdlib only)."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import time
from pathlib import Path
from types import TracebackType


class LockTimeoutError(Exception):
    """Raised when a file lock cannot be acquired within the timeout."""


def _is_pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        import ctypes

        kernel32 = ctypes.windll.kernel32
        process_query_limited_info = 0x1000
        handle = kernel32.OpenProcess(process_query_limited_info, False, pid)
        if not handle:
            return False
        kernel32.CloseHandle(handle)
        return True
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _try_lock_fd(fd: int) -> bool:
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        import msvcrt

        try:
            os.lseek(fd, 1024, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock_fd(fd: int) -> None:
    if sys.platform == "win32":  # pragma: no cover - Windows-specific
        import msvcrt

        with contextlib.suppress(OSError):
            os.lseek(fd, 1024, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        return
    import fcntl

    with contextlib.suppress(OSError):
        fcntl.flock(fd, fcntl.LOCK_UN)


class FileLock:
    """Advisory cross-platform file lock with stale-PID cleanup.

    Note: advisory locks do not guarantee mutual exclusion on network filesystems (NFS/SMB).
    """

    def __init__(
        self,
        lock_path: Path,
        *,
        timeout_seconds: float = 10.0,
        poll_interval: float = 0.05,
    ) -> None:
        self.lock_path = lock_path
        self.timeout_seconds = timeout_seconds
        self.poll_interval = poll_interval
        self._fd: int | None = None

    def _read_lock_pid(self) -> int | None:
        try:
            raw = self.lock_path.read_text(encoding="utf-8").strip()
            if not raw:
                return None
            data = json.loads(raw)
            pid = data.get("pid")
            return int(pid) if isinstance(pid, int) else None
        except (OSError, ValueError, TypeError):
            return None

    def acquire(self) -> None:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        deadline = time.monotonic() + self.timeout_seconds
        while True:
            try:
                fd = os.open(self.lock_path, os.O_CREAT | os.O_RDWR, 0o666)
            except PermissionError as exc:
                if time.monotonic() >= deadline:
                    raise LockTimeoutError(
                        f"Timed out after {self.timeout_seconds:.1f}s waiting "
                        f"for lock {self.lock_path}"
                    ) from exc
                time.sleep(self.poll_interval)
                continue
            if _try_lock_fd(fd):
                if sys.platform != "win32":
                    try:
                        same_inode = os.fstat(fd).st_ino == os.stat(self.lock_path).st_ino
                    except OSError:
                        same_inode = False
                    if not same_inode:
                        _unlock_fd(fd)
                        os.close(fd)
                        continue
                os.ftruncate(fd, 0)
                os.lseek(fd, 0, os.SEEK_SET)
                payload = json.dumps({"pid": os.getpid()}).encode("utf-8")
                os.write(fd, payload)
                self._fd = fd
                return
            os.close(fd)

            if sys.platform == "win32":
                holder_pid = self._read_lock_pid()
                if (
                    holder_pid is not None
                    and holder_pid != os.getpid()
                    and not _is_pid_alive(holder_pid)
                ):
                    # Stale lock left by a dead process; remove and retry immediately.
                    with contextlib.suppress(PermissionError):
                        self.lock_path.unlink(missing_ok=True)
                    continue

            if time.monotonic() >= deadline:
                raise LockTimeoutError(
                    f"Timed out after {self.timeout_seconds:.1f}s waiting for lock {self.lock_path}"
                )
            time.sleep(self.poll_interval)

    def release(self) -> None:
        if self._fd is not None:
            fd = self._fd
            self._fd = None
            _unlock_fd(fd)
            os.close(fd)

    def __enter__(self) -> FileLock:
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.release()
