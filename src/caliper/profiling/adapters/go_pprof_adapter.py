"""Go pprof profiler adapter using `go tool pprof -top` text output (L3)."""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    PostProcessStep,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode, TopFunction

# Example line: `  120ms 40.00% 40.00%  150ms 50.00%  pkg.HotFunc`
_PPROF_TOP_RE = re.compile(
    r"^\s*([0-9.]+)([a-zA-Z]+)\s+([0-9.]+)%\s+[0-9.]+%\s+([0-9.]+)([a-zA-Z]+)\s+[0-9.]+%\s+(.+?)\s*$"
)


def _to_seconds(val: float, unit: str) -> float:
    u = unit.lower()
    if u == "ns":
        return val / 1e9
    if u == "us":
        return val / 1e6
    if u == "ms":
        return val / 1e3
    if u == "s":
        return val
    return val


def _to_bytes(val: float, unit: str) -> int | None:
    u = unit.upper()
    scale = {
        "B": 1,
        "KB": 1024,
        "KIB": 1024,
        "MB": 1024**2,
        "MIB": 1024**2,
        "GB": 1024**3,
        "GIB": 1024**3,
    }.get(u)
    if scale is None:
        return None
    return int(val * scale)


class GoPprofAdapter(ProfilerAdapter):
    """Profiler adapter wrapping `go test -cpuprofile/-memprofile` + `go tool pprof -top`."""

    name = "go-pprof"
    supported_modes = (ProfileMode.CPU, ProfileMode.MEMORY, ProfileMode.ALLOCATION)
    platforms = ("linux", "macos", "windows")
    required_permissions = "standard user (requires Go toolchain)"
    overhead_disclosure = (
        "Go CPU profiling samples at 100 Hz by default (low overhead); memory profiling "
        "samples allocations every 512 KiB by default."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("go")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="go executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found go at {exe}.",
            detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = work_dir
        profile_flag = "-cpuprofile" if mode == ProfileMode.CPU else "-memprofile"
        profile_file = artifact_dir / ("cpu.pprof" if mode == ProfileMode.CPU else "mem.pprof")
        top_file = artifact_dir / "pprof_top.txt"
        extra = list(command[1:]) if command and command[0] == "go" else list(command)
        argv = ("go", "test", "-run", "^$", "-bench", ".", profile_flag, str(profile_file), *extra)
        post = (
            PostProcessStep(
                output_key="pprof_top",
                argv=("go", "tool", "pprof", "-top", str(profile_file)),
                stdout_path=top_file,
            ),
        )
        return ProfilerInvocation(
            argv=argv,
            output_files={"pprof_file": profile_file, "pprof_top": top_file},
            post_commands=post,
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        top_path = output_files.get("pprof_top")
        raw_text = (
            top_path.read_text(encoding="utf-8")
            if top_path is not None and top_path.exists()
            else stdout
        )
        top_fns: list[TopFunction] = []
        allocs: list[AllocationHotspot] = []
        for line in raw_text.splitlines():
            m = _PPROF_TOP_RE.match(line)
            if not m:
                continue
            flat_val, flat_unit = float(m.group(1)), m.group(2)
            cum_val, cum_unit = float(m.group(4)), m.group(5)
            name = m.group(6)
            flat_bytes = _to_bytes(flat_val, flat_unit)
            if flat_bytes is not None:
                allocs.append(AllocationHotspot(location=name, size_bytes=flat_bytes, count=0))
            top_fns.append(
                TopFunction(
                    name=name,
                    self_time_seconds=_to_seconds(flat_val, flat_unit)
                    if flat_unit.endswith("s")
                    else None,
                    cumulative_time_seconds=_to_seconds(cum_val, cum_unit)
                    if cum_unit.endswith("s")
                    else None,
                )
            )
        if not top_fns:
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=["No `go tool pprof -top` function rows found."],
            )
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top_fns[:25],
            allocation_hotspots=allocs[:25],
            peak_memory_bytes=sum(a.size_bytes for a in allocs) if allocs else None,
            metadata={"tool": "go-pprof", "real_tool_verified": self.real_tool_verified},
        )
