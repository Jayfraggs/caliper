"""Cross-platform process resource metric normalization (T2, D-40, D-41).

Honest scope (D-41): this module reports OS-level resource usage (CPU time,
peak RSS, context switches) for an arbitrary child process. It does NOT report
allocation counts for arbitrary commands — those come from language adapters.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ProcessMetrics:
    """Resource metrics for a single child execution; missing values are None, never 0."""

    cpu_user_seconds: float | None = None
    cpu_system_seconds: float | None = None
    cpu_utilisation: float | None = None
    peak_rss_bytes: int | None = None
    io_read_bytes: int | None = None
    io_write_bytes: int | None = None
    voluntary_ctx_switches: int | None = None
    involuntary_ctx_switches: int | None = None
    rss_unit_source: str | None = None
    unavailable_reasons: dict[str, str] = field(default_factory=dict)


def normalize_ru_maxrss(raw_maxrss: int, *, platform_name: str | None = None) -> tuple[int, str]:
    """Convert POSIX `rusage.ru_maxrss` to bytes.

    macOS (`darwin`) reports bytes directly; Linux/other POSIX report KiB.
    """
    plat = (platform_name if platform_name is not None else sys.platform).lower()
    if plat == "darwin":
        return int(raw_maxrss), "ru_maxrss_bytes"
    return int(raw_maxrss) * 1024, "ru_maxrss_kib"


def build_process_metrics_from_rusage(
    rusage: Any,
    wall_seconds: float,
    *,
    platform_name: str | None = None,
) -> ProcessMetrics:
    """Build normalized `ProcessMetrics` from a POSIX `os.wait4` rusage object."""
    cpu_user = float(rusage.ru_utime)
    cpu_sys = float(rusage.ru_stime)
    util = ((cpu_user + cpu_sys) / wall_seconds) if wall_seconds > 0.0 else None
    peak_rss, unit_src = normalize_ru_maxrss(int(rusage.ru_maxrss), platform_name=platform_name)

    reasons: dict[str, str] = {
        "io_read_bytes": "not exposed via POSIX wait4 rusage",
        "io_write_bytes": "not exposed via POSIX wait4 rusage",
    }
    if util is None:
        reasons["cpu_utilisation"] = "wall duration was 0"

    return ProcessMetrics(
        cpu_user_seconds=cpu_user,
        cpu_system_seconds=cpu_sys,
        cpu_utilisation=util,
        peak_rss_bytes=peak_rss,
        io_read_bytes=None,
        io_write_bytes=None,
        voluntary_ctx_switches=int(rusage.ru_nvcsw),
        involuntary_ctx_switches=int(rusage.ru_nivcsw),
        rss_unit_source=unit_src,
        unavailable_reasons=reasons,
    )


def unsupported_process_metrics(reason: str) -> ProcessMetrics:
    """Return an all-None `ProcessMetrics` with an explicit capability reason."""
    keys = (
        "cpu_user_seconds",
        "cpu_system_seconds",
        "cpu_utilisation",
        "peak_rss_bytes",
        "io_read_bytes",
        "io_write_bytes",
        "voluntary_ctx_switches",
        "involuntary_ctx_switches",
    )
    return ProcessMetrics(
        rss_unit_source="unsupported",
        unavailable_reasons={k: reason for k in keys},
    )


def build_process_metrics_from_windows_values(
    user_time_100ns: int,
    kernel_time_100ns: int,
    peak_working_set_bytes: int,
    wall_seconds: float,
) -> ProcessMetrics:
    """Build normalized `ProcessMetrics` from Win32 `GetProcessTimes` + `GetProcessMemoryInfo`."""
    cpu_user = user_time_100ns / 10_000_000.0
    cpu_sys = kernel_time_100ns / 10_000_000.0
    util = ((cpu_user + cpu_sys) / wall_seconds) if wall_seconds > 0.0 else None
    reasons: dict[str, str] = {
        "io_read_bytes": "not collected via GetProcessMemoryInfo/GetProcessTimes",
        "io_write_bytes": "not collected via GetProcessMemoryInfo/GetProcessTimes",
        "voluntary_ctx_switches": "not exposed on Windows",
        "involuntary_ctx_switches": "not exposed on Windows",
    }
    if util is None:
        reasons["cpu_utilisation"] = "wall duration was 0"
    return ProcessMetrics(
        cpu_user_seconds=cpu_user,
        cpu_system_seconds=cpu_sys,
        cpu_utilisation=util,
        peak_rss_bytes=int(peak_working_set_bytes),
        io_read_bytes=None,
        io_write_bytes=None,
        voluntary_ctx_switches=None,
        involuntary_ctx_switches=None,
        rss_unit_source="win32_peak_working_set_bytes",
        unavailable_reasons=reasons,
    )


def collect_windows_process_metrics(
    process_handle: int,
    wall_seconds: float,
) -> ProcessMetrics:
    """Collect CPU time and peak working set on Windows via stdlib `ctypes`."""
    if sys.platform != "win32":
        return unsupported_process_metrics("Win32 process metrics are only available on Windows.")
    try:  # pragma: no cover - exercised on Windows CI
        import ctypes
        from ctypes import wintypes

        class _FILETIME(ctypes.Structure):
            _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]

        class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.windll.kernel32
        ft_create, ft_exit, ft_kernel, ft_user = (
            _FILETIME(),
            _FILETIME(),
            _FILETIME(),
            _FILETIME(),
        )
        handle = wintypes.HANDLE(process_handle)
        if not kernel32.GetProcessTimes(
            handle,
            ctypes.byref(ft_create),
            ctypes.byref(ft_exit),
            ctypes.byref(ft_kernel),
            ctypes.byref(ft_user),
        ):
            return unsupported_process_metrics("GetProcessTimes failed on Windows.")

        pmc = _PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(_PROCESS_MEMORY_COUNTERS)
        k32_mem = getattr(kernel32, "K32GetProcessMemoryInfo", None)
        mem_fn = k32_mem or ctypes.windll.psapi.GetProcessMemoryInfo
        if not mem_fn(handle, ctypes.byref(pmc), pmc.cb):
            return unsupported_process_metrics("GetProcessMemoryInfo failed on Windows.")

        user_100ns = (int(ft_user.dwHighDateTime) << 32) | int(ft_user.dwLowDateTime)
        kernel_100ns = (int(ft_kernel.dwHighDateTime) << 32) | int(ft_kernel.dwLowDateTime)
        return build_process_metrics_from_windows_values(
            user_100ns,
            kernel_100ns,
            int(pmc.PeakWorkingSetSize),
            wall_seconds,
        )
    except (OSError, AttributeError, ValueError) as exc:  # pragma: no cover - Windows-only
        return unsupported_process_metrics(f"Windows ctypes metrics failed: {exc}")


def format_bytes_human(num_bytes: int | float) -> str:
    """Format raw byte counts as KiB/MiB/GiB for human-readable output."""
    val = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if abs(val) < 1024.0 or unit == "TiB":
            return f"{int(val)} B" if unit == "B" else f"{val:.2f} {unit}"
        val /= 1024.0
    return f"{num_bytes} B"
