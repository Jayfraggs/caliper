"""Capability status enum and result model (spec §3)."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CapabilityStatus(StrEnum):
    """Structured availability status for an optional tool or integration."""

    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    UNSUPPORTED_PLATFORM = "unsupported_platform"
    MISSING_DEPENDENCY = "missing_dependency"
    INCOMPATIBLE_VERSION = "incompatible_version"
    EXECUTION_FAILED = "execution_failed"
    RESULTS_UNSUPPORTED = "results_unsupported"


class CapabilityResult(BaseModel):
    """Result of probing an integration or external tool."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    category: str = Field(min_length=1)
    status: CapabilityStatus
    reason: str = Field(min_length=1)
    version: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)
