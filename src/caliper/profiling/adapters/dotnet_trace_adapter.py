"""dotnet-trace Speedscope profiler adapter (L2, fixture-tested)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.adapters.speedscope import parse_speedscope_json
from caliper.profiling.models import ParseStatus, ProfileMode


class DotnetTraceAdapter(ProfilerAdapter):
    """Adapter for `dotnet-trace` collecting Speedscope JSON output."""

    name = "dotnet-trace"
    supported_modes = (ProfileMode.CPU,)
    platforms = ("linux", "macos", "windows")
    required_permissions = "standard user (.NET global tool `dotnet-trace`)"
    overhead_disclosure = (
        "dotnet-trace uses EventPipe sampling; moderate overhead applies. "
        "Timings are not comparable to Release benchmarks."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("dotnet-trace")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="dotnet-trace not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found dotnet-trace at {exe}.",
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
        nettrace_path = artifact_dir / "trace.nettrace"
        speedscope_path = artifact_dir / "trace.speedscope.json"
        argv = (
            "dotnet-trace",
            "collect",
            "--format",
            "speedscope",
            "--output",
            str(nettrace_path),
            "--",
            *command,
        )
        return ProfilerInvocation(
            argv=argv,
            output_files={"nettrace": nettrace_path, "speedscope_json": speedscope_path},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        out_path = output_files.get("speedscope_json")
        raw_text = (
            out_path.read_text(encoding="utf-8")
            if out_path is not None and out_path.exists()
            else stdout
        )
        if not raw_text.strip():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=["Empty Speedscope JSON output from dotnet-trace."],
            )
        data: dict[str, Any] = json.loads(raw_text)
        top_fns = parse_speedscope_json(data)
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top_fns,
            metadata={
                "tool": "dotnet-trace",
                "format": "speedscope",
                "real_tool_verified": self.real_tool_verified,
            },
        )
