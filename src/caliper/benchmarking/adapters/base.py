"""Pure benchmark adapter interface (D-13: no direct I/O or subprocesses)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
from caliper.models import CapabilityResult


@dataclass(frozen=True)
class AdapterInvocation:
    """Commands, env, staged files, and expected outputs built by an adapter."""

    argv: tuple[str, ...]
    env: dict[str, str] = field(default_factory=dict)
    output_files: dict[str, Path] = field(default_factory=dict)
    staged_files: dict[Path, str] = field(default_factory=dict)
    repeats: int = 1  # >1 only for generic wall-clock repetition


@dataclass(frozen=True)
class MetricSeries:
    unit: str
    samples: list[float]
    warmup_samples: list[float] = field(default_factory=list)
    clock: str = "tool_reported"


@dataclass(frozen=True)
class ParsedAdapterOutput:
    metrics: dict[str, MetricSeries]
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class BenchmarkAdapter(ABC):
    """Base class for pure benchmark framework adapters."""

    name: str
    category_support: Literal["native", "custom"] = "custom"
    platforms: tuple[str, ...] = ("linux", "macos", "windows")
    required_tools: tuple[str, ...] = ()
    sampling_honor_mode: Literal["exact", "minimum", "unsupported"] = "exact"
    warmup_note: str | None = None
    real_tool_verified: bool = False

    @abstractmethod
    def detect(self) -> CapabilityResult:
        """Probe whether required tools are available."""

    @abstractmethod
    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        """Build command invocation and expected output paths without side effects."""

    @abstractmethod
    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        """Parse tool output into raw samples and metadata."""
