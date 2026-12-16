"""Linux perf, cargo-flamegraph, and samply profiler adapters (L6)."""

from __future__ import annotations

import sys
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import ParseStatus, ProfileMode, TopFunction


def parse_folded_stacks(text: str) -> list[TopFunction]:
    """Parse `frame1;frame2 count` folded stack lines into TopFunction entries."""
    counts: Counter[str] = Counter()
    for line in text.splitlines():
        s = line.strip()
        if not s or " " not in s:
            continue
        stack_part, _, cnt_str = s.rpartition(" ")
        if not cnt_str.isdigit():
            continue
        leaf = stack_part.rsplit(";", 1)[-1]
        counts[leaf] += int(cnt_str)
    return [TopFunction(name=name, call_count=cnt) for name, cnt in counts.most_common(25)]


class PerfAdapter(ProfilerAdapter):
    name = "perf"
    supported_modes = (ProfileMode.CPU,)
    platforms = ("linux",)
    required_permissions = "perf_event_paranoid <= 1 or CAP_PERFMON/root"
    overhead_disclosure = (
        "Linux perf samples hardware/software events at low overhead; "
        "symbol resolution requires debug symbols (-g)."
    )
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        if not sys.platform.startswith("linux"):
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNSUPPORTED_PLATFORM,
                reason="Linux perf is only supported on Linux",
            )
        exe = find_executable("perf")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="perf executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found perf at {exe}",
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
        out_data = artifact_dir / "perf.data"
        argv = ("perf", "record", "-F", "99", "-g", "-o", str(out_data), "--", *command)
        return ProfilerInvocation(argv=argv, output_files={"perf_data": out_data})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stdout
        low = stderr.lower()
        if "perf_event_paranoid" in low or "permission" in low or "not permitted" in low:
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[
                    "perf permission denied (check /proc/sys/kernel/perf_event_paranoid; "
                    "ask before changing system settings)."
                ],
                metadata={"permission_error": True},
            )
        folded = output_files.get("folded")
        if folded and folded.is_file():
            top = parse_folded_stacks(folded.read_text(encoding="utf-8", errors="replace"))
            return ParsedProfileOutput(parse_status=ParseStatus.PARSED, top_functions=top)
        return ParsedProfileOutput(
            parse_status=ParseStatus.UNSUPPORTED_FORMAT,
            warnings=["Raw perf.data preserved; folded stack export not provided."],
        )


class CargoFlamegraphAdapter(ProfilerAdapter):
    name = "cargo-flamegraph"
    supported_modes = (ProfileMode.CPU,)
    platforms = ("linux", "macos")
    required_permissions = "perf/DTrace permissions depending on OS"
    overhead_disclosure = (
        "cargo-flamegraph wraps perf/DTrace sampling; compile release with "
        "debug symbols (`debug = true` in Cargo.toml) for readable stacks."
    )
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        exe = find_executable("cargo-flamegraph")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="cargo-flamegraph executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found cargo-flamegraph at {exe}",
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
        svg = artifact_dir / "flamegraph.svg"
        argv = ("cargo", "flamegraph", "-o", str(svg), "--", *command)
        return ProfilerInvocation(argv=argv, output_files={"flamegraph": svg})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr)
        svg = output_files.get("flamegraph")
        refs = [str(svg)] if svg and svg.is_file() else []
        return ParsedProfileOutput(
            parse_status=ParseStatus.UNSUPPORTED_FORMAT,
            flamegraph_refs=refs,
            warnings=[
                "SVG flamegraph preserved; structured function table requires folded stacks."
            ],
        )


class SamplyAdapter(ProfilerAdapter):
    name = "samply"
    supported_modes = (ProfileMode.CPU,)
    platforms = ("linux", "macos", "windows")
    overhead_disclosure = "samply is a low-overhead sampling profiler."
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        exe = find_executable("samply")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="samply executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found samply at {exe}",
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
        out_json = artifact_dir / "samply.json.gz"
        argv = ("samply", "record", "--save-only", "-o", str(out_json), "--", *command)
        return ProfilerInvocation(argv=argv, output_files={"samply": out_json})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr, output_files)
        return ParsedProfileOutput(
            parse_status=ParseStatus.UNSUPPORTED_FORMAT,
            warnings=[
                "Raw samply profile preserved; Firefox Profiler JSON parsing not yet implemented."
            ],
        )
