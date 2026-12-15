"""Caliper configuration schema 1.0 (P1 keys only, per D-08)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CURRENT_CONFIG_VERSION = "1.0"


class ProjectConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="auto", min_length=1)
    root: str = Field(default=".", min_length=1)
    detection: Literal["automatic", "manual"] = "automatic"


class PlatformConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: Literal["auto", "linux", "windows", "macos"] = "auto"


class StorageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Literal["json"] = "json"
    directory: str = Field(default=".caliper", min_length=1)


class SafetyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    autonomy: Literal["guarded"] = "guarded"
    allow_production_targets: bool = False
    require_approval_for_dependencies: bool = True
    require_approval_for_destructive_operations: bool = True
    default_timeout_seconds: int = Field(default=300, ge=1)


class CaliperConfig(BaseModel):
    """Top-level configuration model for schema 1.0."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    platform: PlatformConfig = Field(default_factory=PlatformConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
