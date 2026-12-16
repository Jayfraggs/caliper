"""Generic user-supplied profiler adapter (L6)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import ParseStatus, ProfileMode


class GenericProfilerAdapter(ProfilerAdapter):
    name = "generic"
    supported_modes = tuple(ProfileMode)
    overhead_disclosure = (
        "Generic profiler runs a user-supplied command; instrumentation or sampling "
        "overhead depends on the chosen external tool."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason="Generic user-command profiler wrapper is available",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = (mode, work_dir, artifact_dir)
        return ProfilerInvocation(argv=tuple(command))

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr, output_files)
        return ParsedProfileOutput(
            parse_status=ParseStatus.UNSUPPORTED_FORMAT,
            warnings=["Generic profiler output preserved as opaque; no structured parser applied."],
        )
