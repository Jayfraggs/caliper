"""Detection data models (L4)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FindingCategory(StrEnum):
    LANGUAGE = "language"
    FRAMEWORK = "framework"
    RUNTIME = "runtime"
    PACKAGE_MANAGER = "package_manager"
    BUILD_SYSTEM = "build_system"
    TEST_FRAMEWORK = "test_framework"
    BENCHMARK_FRAMEWORK = "benchmark_framework"
    PROFILER = "profiler"
    ENTRY_POINT = "entry_point"
    CONFIG_FILE = "config_file"


class Confidence(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class DeclaredVsObserved(StrEnum):
    DECLARED = "declared"
    OBSERVED = "observed"


class Evidence(BaseModel):
    """Excerpt-free evidence reference pointing to a file and key/line."""

    model_config = ConfigDict(extra="forbid")

    path: str
    ref: str


class Finding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: FindingCategory
    name: str
    version: str | None = None
    confidence: Confidence
    evidence: list[Evidence] = Field(default_factory=list)
    declared_vs_observed: DeclaredVsObserved


class Conflict(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    message: str
    evidence: list[Evidence] = Field(default_factory=list)


class HotspotHeuristic(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    reason: str
    confidence: Confidence = Confidence.LOW


class Suggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    reason: str
    evidence: list[Evidence] = Field(default_factory=list)
    optional_install_requires_approval: bool = False


class DetectorResult(BaseModel):
    """Per-detector contract status, inspected inputs, and limitations."""

    model_config = ConfigDict(extra="forbid")

    name: str
    ecosystem: str
    inspects: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    status: str = "ok"
    error: str | None = None


class RootInspection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    root: str
    ecosystems: list[str] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    conflicts: list[Conflict] = Field(default_factory=list)
    missing_tools: list[str] = Field(default_factory=list)
    suggestions: list[Suggestion] = Field(default_factory=list)
    heuristics: list[HotspotHeuristic] = Field(default_factory=list)
    file_census: dict[str, int] = Field(default_factory=dict)
    detectors: list[DetectorResult] = Field(default_factory=list)
    deep_scanned: bool = False
    note: str | None = None


class InspectionReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    project_id: str
    project_name: str
    root: str
    detection_mode: str = "automatic"
    truncated: bool = False
    truncation_reasons: list[str] = Field(default_factory=list)
    roots: list[RootInspection] = Field(default_factory=list)
    environment: dict[str, Any] = Field(default_factory=dict)
    git: dict[str, Any] = Field(default_factory=dict)
    capabilities: list[dict[str, Any]] = Field(default_factory=list)
