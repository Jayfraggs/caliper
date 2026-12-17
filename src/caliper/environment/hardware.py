"""Extended hardware, RAM, power/thermal, and runtime version inspection (L4)."""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path
from typing import Any

from caliper.environment.basic import EnvironmentSnapshot, capture_environment
from caliper.execution import CommandRunner, ExecutionClassification, find_executable


def _read_linux_cpu_and_ram() -> tuple[str | None, int | None, int | None]:
    cpu_model: str | None = None
    physical_cores: int | None = None
    ram_bytes: int | None = None

    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.is_file():
        try:
            text = cpuinfo.read_text(encoding="utf-8", errors="replace")
            phys_ids: set[tuple[str, str]] = set()
            cur_phys = "0"
            cur_core = ""
            for line in text.splitlines():
                if ":" not in line:
                    if cur_core:
                        phys_ids.add((cur_phys, cur_core))
                        cur_core = ""
                    continue
                k, v = (part.strip() for part in line.split(":", 1))
                if k == "model name" and cpu_model is None and v:
                    cpu_model = v
                elif k == "physical id":
                    cur_phys = v
                elif k == "core id":
                    cur_core = v
            if cur_core:
                phys_ids.add((cur_phys, cur_core))
            if phys_ids:
                physical_cores = len(phys_ids)
        except OSError:
            pass

    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        try:
            for line in meminfo.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        ram_bytes = int(parts[1]) * 1024
                    break
        except OSError:
            pass

    return cpu_model, physical_cores, ram_bytes


def _probe_runtime_versions(project_root: Path) -> dict[str, str | None]:
    runner = CommandRunner(project_root, default_timeout_seconds=2.0)
    probes: dict[str, list[str]] = {
        "node": ["node", "--version"],
        "rustc": ["rustc", "--version"],
        "cargo": ["cargo", "--version"],
        "go": ["go", "version"],
        "java": ["java", "-version"],
        "dotnet": ["dotnet", "--version"],
        "gcc": ["gcc", "--version"],
        "clang": ["clang", "--version"],
    }
    versions: dict[str, str | None] = {}
    for name, argv in probes.items():
        if find_executable(argv[0]) is None:
            versions[name] = None
            continue
        res = runner.run(argv, timeout_seconds=2.0)
        if res.classification == ExecutionClassification.OK:
            out = (res.stdout or res.stderr).strip().splitlines()
            versions[name] = out[0].strip() if out else None
        else:
            versions[name] = None
    return versions


def capture_full_environment(project_root: Path) -> dict[str, Any]:
    """Capture extended hardware, OS, and runtime versions; missing fields are None + reason."""
    base: EnvironmentSnapshot = capture_environment()
    missing = dict(base.missing_reasons)
    cpu_model: str | None = None
    physical_cores: int | None = None
    ram_bytes: int | None = None

    if sys.platform.startswith("linux"):
        cpu_model, physical_cores, ram_bytes = _read_linux_cpu_and_ram()
    elif sys.platform == "darwin":  # pragma: no cover - macOS
        runner = CommandRunner(project_root, default_timeout_seconds=2.0)
        r_cpu = runner.run(["sysctl", "-n", "machdep.cpu.brand_string"])
        if r_cpu.classification == ExecutionClassification.OK and r_cpu.stdout.strip():
            cpu_model = r_cpu.stdout.strip()
        else:
            r_model = runner.run(["sysctl", "-n", "hw.model"])
            if r_model.classification == ExecutionClassification.OK and r_model.stdout.strip():
                cpu_model = r_model.stdout.strip()
        r_phys = runner.run(["sysctl", "-n", "hw.physicalcpu"])
        if r_phys.classification == ExecutionClassification.OK and r_phys.stdout.strip().isdigit():
            physical_cores = int(r_phys.stdout.strip())
        elif base.cpu_count is not None:
            physical_cores = base.cpu_count
        r_mem = runner.run(["sysctl", "-n", "hw.memsize"])
        if r_mem.classification == ExecutionClassification.OK and r_mem.stdout.strip().isdigit():
            ram_bytes = int(r_mem.stdout.strip())
    elif sys.platform == "win32":  # pragma: no cover - Windows
        import ctypes

        cpu_model = os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor() or None
        physical_cores = base.cpu_count

        class _MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        mem_status = _MemoryStatusEx()
        mem_status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem_status)):  # type: ignore[attr-defined]
            ram_bytes = int(mem_status.ullTotalPhys)

    if cpu_model is None:
        cpu_model = platform.processor().strip() or None
    if cpu_model is None:
        missing["cpu_model"] = "not observable on this platform"
    if physical_cores is None:
        missing["physical_cores"] = "not observable on this platform"
    if ram_bytes is None:
        missing["total_ram_bytes"] = "not observable on this platform"

    # Power/thermal state is not reliably observable without vendor tools
    missing["power_thermal_state"] = "not observable on this platform"

    runtimes = _probe_runtime_versions(project_root)

    return {
        **base.model_dump(mode="json"),
        "cpu_model": cpu_model,
        "logical_cores": base.cpu_count,
        "physical_cores": physical_cores,
        "total_ram_bytes": ram_bytes,
        "power_thermal_state": None,
        "runtimes": runtimes,
        "missing_reasons": missing,
    }
