"""Profiling data models (schema 1.0, L6)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ProfileMode(StrEnum):
    CPU = "cpu"
    MEMORY = "memory"
    ALLOCATION = "allocation"
    IO = "io"
    STARTUP = "startup"
    CONCURRENCY = "concurrency"
    GPU = "gpu"
    NETWORK = "network"


class ProfileStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    INTERRUPTED = "interrupted"
    EXECUTION_FAILED = "execution_failed"
    PERMISSION_DENIED = "permission_denied"


class ParseStatus(StrEnum):
    PARSED = "parsed"
    UNSUPPORTED_FORMAT = "unsupported_format"
    FAILED = "failed"


class TopFunction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    self_time_seconds: float | None = None
    cumulative_time_seconds: float | None = None
    call_count: int | None = None
    location: str | None = None


class AllocationHotspot(BaseModel):
    model_config = ConfigDict(extra="forbid")

    location: str
    size_bytes: int
    count: int


class CallTreeNode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    self_time_seconds: float | None = None
    cumulative_time_seconds: float | None = None
    children: list[CallTreeNode] = Field(default_factory=list)


class ProfileRecord(BaseModel):
    """Normalised profile record; never interchangeable with BenchmarkRun."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    project_id: str
    tool: str
    tool_version: str | None = None
    mode: ProfileMode
    target: str
    environment_id: str
    started_at: datetime
    ended_at: datetime
    duration_seconds: float = Field(ge=0.0)
    status: ProfileStatus
    overhead_disclosure: str
    original_output: list[str] = Field(default_factory=list)
    original_hashes: dict[str, str] = Field(default_factory=dict)
    parse_status: ParseStatus
    top_functions: list[TopFunction] = Field(default_factory=list)
    call_tree: list[CallTreeNode] = Field(default_factory=list)
    allocation_hotspots: list[AllocationHotspot] = Field(default_factory=list)
    peak_memory_bytes: int | None = None
    memory_timeline: list[dict[str, Any]] = Field(default_factory=list)
    flamegraph_refs: list[str] = Field(default_factory=list)
    io_waits: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    related_run_id: str | None = None
    related_benchmark: str | None = None
