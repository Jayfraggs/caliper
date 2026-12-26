"""Immutable environment records and comparability classifier (L4, T5)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from caliper.environment.git_info import inspect_git
from caliper.environment.hardware import capture_full_environment
from caliper.execution import CommandRunner, ExecutionClassification

# Thresholds for promoting severe instantaneous CPU contention shifts from soft to hard
# incompatibility. Avoids false positives from stale 1-minute VM boot load averages.
CPU_UTIL_SPIKE_PCT = 85.0
CPU_UTIL_DELTA_PCT = 40.0

HARD_FIELDS = (
    "os_name",
    "architecture",
    "cpu_model",
    "logical_cores",
    "physical_cores",
    "total_ram_bytes",
    "runtimes",
    "tool_versions",
)
SOFT_FIELDS = (
    "os_release",
    "git_commit",
    "git_dirty",
    "load_average",
    "cpu_utilization_pct",
    "selected_env_vars",
    "power_thermal_state",
)


def _sample_linux_cpu_pct(window_sec: float = 0.2) -> float | None:
    """Sample instantaneous host CPU utilization (%) on Linux from /proc/stat."""
    try:
        stat_path = Path("/proc/stat")

        def _read() -> tuple[int, int]:
            line = stat_path.read_text(encoding="utf-8").splitlines()[0]
            vals = [int(x) for x in line.split()[1:]]
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            return idle, sum(vals)

        i1, t1 = _read()
        time.sleep(window_sec)
        i2, t2 = _read()
        dt = t2 - t1
        if dt <= 0:
            return None
        busy = max(0, dt - (i2 - i1))
        return round(min(100.0, (busy / dt) * 100.0), 2)
    except (OSError, ValueError, IndexError):
        return None


def _sample_macos_cpu_pct(project_root: Path) -> float | None:
    """Sample instantaneous host CPU utilization (%) on macOS via non-root top."""
    try:
        runner = CommandRunner(project_root, default_timeout_seconds=10.0)
        res = runner.run(["top", "-l", "2", "-n", "0", "-s", "1"], timeout_seconds=10.0)
        if res.classification != ExecutionClassification.OK:
            return None
        matches = re.findall(r"CPU usage:.*?([0-9]+(?:\.[0-9]+)?)%\s*idle", res.stdout)
        if not matches:
            return None
        idle = float(matches[-1])
        return round(max(0.0, min(100.0, 100.0 - idle)), 2)
    except (OSError, ValueError):
        return None


def _sample_windows_cpu_pct(window_sec: float = 0.2) -> float | None:
    """Sample total host CPU utilization (%) on Windows using stdlib GetSystemTimes."""
    try:
        import ctypes
        from ctypes import wintypes

        class _FileTime(ctypes.Structure):
            _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

        def _read() -> tuple[int, int]:
            idle, kernel, user = _FileTime(), _FileTime(), _FileTime()
            ok = ctypes.windll.kernel32.GetSystemTimes(  # type: ignore[attr-defined]
                ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
            )
            if not ok:
                raise OSError("GetSystemTimes failed")
            i_val = (idle.high << 32) | idle.low
            k_val = (kernel.high << 32) | kernel.low
            u_val = (user.high << 32) | user.low
            return i_val, k_val + u_val

        i1, t1 = _read()
        time.sleep(window_sec)
        i2, t2 = _read()
        dt = t2 - t1
        if dt <= 0:
            return None
        busy = max(0, dt - (i2 - i1))
        return round(min(100.0, (busy / dt) * 100.0), 2)
    except (OSError, AttributeError, ImportError):
        return None


def _sample_cpu_utilization_pct(project_root: Path) -> float | None:
    """Sample instantaneous host CPU utilization (%) on Linux, macOS, or Windows."""
    if sys.platform == "win32":
        return _sample_windows_cpu_pct()
    if sys.platform == "darwin":
        return _sample_macos_cpu_pct(project_root)
    if sys.platform.startswith("linux"):
        return _sample_linux_cpu_pct()
    return None


class EnvironmentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    os_name: str
    os_release: str | None = None
    architecture: str | None = None
    cpu_model: str | None = None
    logical_cores: int | None = None
    physical_cores: int | None = None
    total_ram_bytes: int | None = None
    runtimes: dict[str, str | None] = Field(default_factory=dict)
    tool_versions: dict[str, str] = Field(default_factory=dict)
    git_commit: str | None = None
    git_dirty: bool | None = None
    selected_env_vars: dict[str, str] = Field(default_factory=dict)
    load_average: tuple[float, float, float] | None = None
    cpu_utilization_pct: float | None = None
    power_thermal_state: str | None = None


class FieldDifference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    kind: Literal["hard", "soft", "unknown"]
    left: Any
    right: Any


class EnvironmentComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["identical", "compatible", "different", "unknown"]
    hard_differences: list[FieldDifference] = Field(default_factory=list)
    soft_differences: list[FieldDifference] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)


def capture_environment_record(
    project_root: Path,
    *,
    extra_env_vars: Sequence[str] = (),
    tool_versions: dict[str, str] | None = None,
) -> EnvironmentRecord:
    """Capture an immutable environment record with content-hashed stable ID."""
    full = capture_full_environment(project_root)
    git_info = inspect_git(project_root)
    selected_env = {k: os.environ[k] for k in sorted(extra_env_vars) if k in os.environ}

    load_avg: tuple[float, float, float] | None = None
    if hasattr(os, "getloadavg"):
        try:
            l1, l5, l15 = os.getloadavg()
            load_avg = (round(l1, 3), round(l5, 3), round(l15, 3))
        except OSError:
            load_avg = None
    cpu_util_pct = _sample_cpu_utilization_pct(project_root)

    core_payload = {
        "os_name": full["os_name"],
        "os_release": full["os_release"],
        "architecture": full["architecture"],
        "cpu_model": full["cpu_model"],
        "logical_cores": full["logical_cores"],
        "physical_cores": full["physical_cores"],
        "total_ram_bytes": full["total_ram_bytes"],
        "runtimes": full["runtimes"],
        "tool_versions": dict(tool_versions or {}),
        "git_commit": git_info.get("head_commit"),
        "git_dirty": git_info.get("dirty"),
        "selected_env_vars": selected_env,
        "load_average": load_avg,
        "cpu_utilization_pct": cpu_util_pct,
        "power_thermal_state": full["power_thermal_state"],
    }
    digest = hashlib.sha256(
        json.dumps(core_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]

    return EnvironmentRecord(id=f"env-{digest}", **core_payload)


def compare_environments(a: EnvironmentRecord, b: EnvironmentRecord) -> EnvironmentComparison:
    """Classify comparability between two environment records."""
    hard_diffs: list[FieldDifference] = []
    soft_diffs: list[FieldDifference] = []
    unknown: list[str] = []

    for f in HARD_FIELDS:
        va = getattr(a, f)
        vb = getattr(b, f)
        if va is None or vb is None:
            if va != vb:
                hard_diffs.append(FieldDifference(field=f, kind="hard", left=va, right=vb))
            else:
                unknown.append(f)
        elif va != vb:
            hard_diffs.append(FieldDifference(field=f, kind="hard", left=va, right=vb))

    for f in SOFT_FIELDS:
        va = getattr(a, f)
        vb = getattr(b, f)
        if va != vb:
            soft_diffs.append(FieldDifference(field=f, kind="soft", left=va, right=vb))

    # Promote severe instantaneous CPU contention shifts to hard differences so
    # comparing a quiet baseline against a CPU-saturated candidate returns INCONCLUSIVE.
    if a.cpu_utilization_pct is not None and b.cpu_utilization_pct is not None:
        ua, ub = float(a.cpu_utilization_pct), float(b.cpu_utilization_pct)
        if max(ua, ub) >= CPU_UTIL_SPIKE_PCT and abs(ub - ua) >= CPU_UTIL_DELTA_PCT:
            hard_diffs.append(
                FieldDifference(
                    field="cpu_utilization_pct",
                    kind="hard",
                    left=a.cpu_utilization_pct,
                    right=b.cpu_utilization_pct,
                )
            )

    if hard_diffs:
        status: Literal["identical", "compatible", "different", "unknown"] = "different"
    elif unknown and not soft_diffs:
        status = "unknown"
    elif soft_diffs:
        status = "compatible"
    else:
        status = "identical"

    return EnvironmentComparison(
        status=status,
        hard_differences=hard_diffs,
        soft_differences=soft_diffs,
        unknown_fields=unknown,
    )
