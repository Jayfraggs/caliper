"""Pure profiler adapter interface (D-13: no direct subprocess or store I/O)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.models import (
    AllocationHotspot,
    CallTreeNode,
    ParseStatus,
    ProfileMode,
    TopFunction,
)


@dataclass(frozen=True)
class PostProcessStep:
    output_key: str
    argv: tuple[str, ...]
    stdout_path: Path | None = None


@dataclass(frozen=True)
class ProfilerInvocation:
    argv: tuple[str, ...]
    env: dict[str, str] = field(default_factory=dict)
    output_files: dict[str, Path] = field(default_factory=dict)
    staged_files: dict[Path, str] = field(default_factory=dict)
    post_commands: tuple[PostProcessStep, ...] = ()


@dataclass(frozen=True)
class ParsedProfileOutput:
    parse_status: ParseStatus
    top_functions: list[TopFunction] = field(default_factory=list)
    call_tree: list[CallTreeNode] = field(default_factory=list)
    allocation_hotspots: list[AllocationHotspot] = field(default_factory=list)
    peak_memory_bytes: int | None = None
    flamegraph_refs: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class ProfilerAdapter(ABC):
    """Base class for modular profiler adapters."""

    name: str
    supported_modes: tuple[ProfileMode, ...]
    platforms: tuple[str, ...] = ("linux", "macos", "windows")
    required_permissions: str = "standard user"
    overhead_disclosure: str
    real_tool_verified: bool = False

    @abstractmethod
    def detect(self) -> CapabilityResult:
        """Probe whether the profiler is available."""

    def validate_compatibility(self, mode: ProfileMode) -> CapabilityResult | None:
        if mode not in self.supported_modes:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.RESULTS_UNSUPPORTED,
                reason=f"Profiler {self.name!r} does not support mode {mode.value!r}.",
            )
        return None

    @abstractmethod
    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        """Build command invocation without spawning processes."""

    @abstractmethod
    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        """Parse preserved raw output into normalised sections."""
