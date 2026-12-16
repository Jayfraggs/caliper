"""Python stdlib cProfile adapter (L6)."""

from __future__ import annotations

import pstats
import sys
from collections.abc import Sequence
from pathlib import Path

from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import ParseStatus, ProfileMode, TopFunction


class CProfileAdapter(ProfilerAdapter):
    name = "cprofile"
    supported_modes = (ProfileMode.CPU,)
    overhead_disclosure = (
        "cProfile uses deterministic Python call-hook tracing; per-call overhead "
        "inflates short-function timings relative to uninstrumented runs."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            version=f"{sys.version_info.major}.{sys.version_info.minor}",
            reason="Python stdlib cProfile is always available",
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
        prof_path = artifact_dir / "cprofile.prof"
        target = list(command)
        # Accept either `[python, script.py, ...]` or `[script.py, ...]`
        if target and Path(target[0]).name.startswith("python"):
            target = target[1:]
        if target and target[0] == "-m":
            argv = [sys.executable, "-m", "cProfile", "-o", str(prof_path), *target]
        else:
            argv = [sys.executable, "-m", "cProfile", "-o", str(prof_path), *target]
        return ProfilerInvocation(argv=tuple(argv), output_files={"prof": prof_path})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr)
        prof_path = output_files["prof"]
        if not prof_path.is_file():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"cProfile output file missing: {prof_path}"],
            )
        stats = pstats.Stats(str(prof_path))
        stats.sort_stats("tottime")
        rows: list[TopFunction] = []
        raw_stats = getattr(stats, "stats", {})
        ordered = sorted(
            raw_stats.items(),
            key=lambda kv: float(kv[1][2]),
            reverse=True,
        )[:25]
        for (filename, lineno, funcname), (cc, nc, tt, ct, _callers) in ordered:
            _ = cc
            rows.append(
                TopFunction(
                    name=funcname,
                    self_time_seconds=float(tt),
                    cumulative_time_seconds=float(ct),
                    call_count=int(nc),
                    location=f"{filename}:{lineno}",
                )
            )
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=rows,
            metadata={"total_calls": getattr(stats, "total_calls", None)},
        )
