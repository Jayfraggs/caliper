"""py-spy sampling profiler adapter (L6)."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.adapters.speedscope import parse_speedscope_json
from caliper.profiling.models import ParseStatus, ProfileMode


class PySpyAdapter(ProfilerAdapter):
    name = "py-spy"
    supported_modes = (ProfileMode.CPU,)
    required_permissions = "ptrace / CAP_SYS_PTRACE on Linux; root on macOS"
    overhead_disclosure = (
        "py-spy is a low-overhead out-of-process sampling profiler; sampling "
        "quantizes short calls and adds minor ptrace pause overhead."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("py-spy")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="py-spy executable not found on PATH",
                detail={"real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found py-spy at {exe}",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = (mode, work_dir)
        out_json = artifact_dir / "pyspy.speedscope.json"
        argv = ("py-spy", "record", "--format", "speedscope", "-o", str(out_json), "--", *command)
        return ProfilerInvocation(argv=argv, output_files={"speedscope": out_json})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stdout
        low = stderr.lower()
        if any(tok in low for tok in ("permission denied", "ptrace", "operation not permitted")):
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"py-spy permission error: {stderr.strip()}"],
                metadata={"permission_error": True},
            )
        out_path = output_files["speedscope"]
        if not out_path.is_file():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"py-spy output missing: {out_path}"],
            )
        data = json.loads(out_path.read_text(encoding="utf-8"))
        frames = data.get("shared", {}).get("frames", [])
        profiles = data.get("profiles", [])
        if not profiles or not frames:
            return ParsedProfileOutput(
                parse_status=ParseStatus.UNSUPPORTED_FORMAT,
                warnings=["Speedscope JSON had no frames/profiles; raw file preserved."],
            )
        top = parse_speedscope_json(data)
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top,
            flamegraph_refs=[str(out_path)],
            metadata={"tool": "py-spy", "real_tool_verified": self.real_tool_verified},
        )
