"""Memray memory/allocation profiler adapter (L1, Linux/macOS only, fixture-tested)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    PostProcessStep,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode


class MemrayAdapter(ProfilerAdapter):
    """Memray capture + machine-readable `memray stats --json` parser."""

    name = "memray"
    supported_modes = (ProfileMode.MEMORY, ProfileMode.ALLOCATION)
    platforms = ("linux", "macos")
    required_permissions = "standard user (Linux/macOS only; Windows unsupported)"
    overhead_disclosure = (
        "Memray intercepts native and Python allocations via LD_PRELOAD/hooks; "
        "overhead scales with allocation rate."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        if sys.platform == "win32":
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="memray is supported on Linux/macOS only (Windows unsupported).",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        exe = find_executable("memray")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="memray executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found memray at {exe}.",
            detail={
                "implemented": True,
                "path": str(exe),
                "real_tool_verified": self.real_tool_verified,
            },
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = (mode, work_dir)
        capture_path = artifact_dir / "memray.bin"
        stats_path = artifact_dir / "memray_stats.json"
        args = list(command)
        if args and Path(args[0]).name.startswith("python"):
            args = args[1:]
        argv = ("memray", "run", "-f", "-o", str(capture_path), *args)
        post = (
            PostProcessStep(
                output_key="stats_json",
                argv=("memray", "stats", "--json", "-f", "-o", str(stats_path), str(capture_path)),
            ),
        )
        return ProfilerInvocation(
            argv=argv,
            output_files={"capture": capture_path, "stats_json": stats_path},
            post_commands=post,
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        stats_path = output_files.get("stats_json")
        raw_text = (
            stats_path.read_text(encoding="utf-8")
            if stats_path is not None and stats_path.exists()
            else stdout
        )
        if not raw_text.strip():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[
                    "No memray stats JSON supplied. Run `memray stats --json <capture.bin>` "
                    "to produce machine-readable output."
                ],
            )
        data: dict[str, Any] = json.loads(raw_text)
        peak_raw = data.get("peak_memory") or data.get("metadata", {}).get("peak_memory")
        peak_bytes = int(peak_raw) if peak_raw is not None else None

        allocs: list[AllocationHotspot] = []
        top_allocs = (
            data.get("top_allocations_by_size")
            or data.get("top_locations_by_size")
            or data.get("top_allocations")
            or []
        )
        for entry in top_allocs:
            loc = entry.get("location")
            if isinstance(loc, dict):
                fn = loc.get("function", "<unknown>")
                fname = loc.get("file", "")
                lineno = loc.get("line", "")
                loc_str = f"{fname}:{lineno} ({fn})" if fname else str(fn)
            else:
                loc_str = str(loc or "<unknown>")
            size_b = int(entry.get("size", 0) or 0)
            count = entry.get("count")
            allocs.append(
                AllocationHotspot(
                    location=loc_str,
                    size_bytes=size_b,
                    count=int(count) if count is not None else 0,
                )
            )
        allocs.sort(key=lambda a: a.size_bytes, reverse=True)
        capture_file = output_files.get("capture")
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            allocation_hotspots=allocs[:25],
            peak_memory_bytes=peak_bytes,
            metadata={
                "tool": "memray",
                "capture_file": capture_file.name if capture_file else None,
                "real_tool_verified": self.real_tool_verified,
            },
        )
