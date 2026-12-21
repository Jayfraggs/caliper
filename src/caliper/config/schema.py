"""Caliper configuration schema 1.3 (P1 + P3 + P5 + P6 keys, per D-08 and D-16)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CURRENT_CONFIG_VERSION = "1.7"


class ProjectConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(default="auto", min_length=1)
    root: str = Field(default=".", min_length=1)
    detection: Literal["automatic", "manual"] = "automatic"


class PlatformConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target: Literal["auto", "linux", "windows", "macos"] = "auto"


class StorageRetentionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw_data_days: int = Field(default=90, ge=1)
    reports_days: int = Field(default=90, ge=1)
    profiles_days: int = Field(default=90, ge=1)
    cache_days: int = Field(default=30, ge=1)


class StorageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backend: Literal["json"] = "json"
    directory: str = Field(default=".caliper", min_length=1)
    retain_raw_data: bool = True
    sqlite_index: bool = False
    retention: StorageRetentionConfig = Field(default_factory=StorageRetentionConfig)


class ReliabilityThresholdsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_cv_warning: float = Field(default=0.25, gt=0.0)


class BenchmarkingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    warmup_iterations: int = Field(default=5, ge=0)
    measurement_iterations: int = Field(default=30, ge=1)
    minimum_samples: int = Field(default=20, ge=1)
    timeout_seconds: int = Field(default=300, ge=1)
    save_raw_samples: bool = True
    extra_env_vars: list[str] = Field(default_factory=list)
    reliability: ReliabilityThresholdsConfig = Field(default_factory=ReliabilityThresholdsConfig)


class ProfilingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_mode: Literal["auto", "cpu", "memory", "allocation"] = "auto"
    timeout_seconds: int = Field(default=600, ge=1)
    preserve_original_output: Literal[True] = True


class AnalysisConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confidence_level: float = Field(default=0.95, gt=0.5, lt=1.0)
    minimum_samples: int = Field(default=20, ge=1)
    flag_high_variance: bool = True


class RegressionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_policy: Literal["warning", "fail", "strict"] = "warning"
    compare_environment: bool = True
    require_correctness_tests: bool = True


class OptimisationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    execution_mode: Literal["guided"] = "guided"
    require_baseline: bool = True
    require_correctness_tests: bool = True
    auto_revert_failed_changes: Literal[False] = False
    sensitive_file_patterns: list[str] = Field(
        default_factory=lambda: [
            "auth",
            "security",
            "permission",
            "crypto",
            "token",
            "secret",
            "password",
        ]
    )


def _default_report_formats() -> list[Literal["markdown", "json"]]:
    return ["markdown", "json"]


class ReportingConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    formats: list[Literal["markdown", "json"]] = Field(default_factory=_default_report_formats)
    output_directory: str = Field(default=".caliper/reports", min_length=1)


class SafetyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    autonomy: Literal["guarded"] = "guarded"
    allow_production_targets: bool = False
    require_approval_for_dependencies: bool = True
    require_approval_for_destructive_operations: bool = True
    default_timeout_seconds: int = Field(default=300, ge=1)
    max_parallel_benchmarks: int = Field(default=1, ge=1)
    load_test_allowed_hosts: list[str] = Field(default_factory=list)
    load_test_max_duration_seconds: int = Field(default=60, ge=1)
    load_test_max_virtual_users: int = Field(default=50, ge=1)
    load_test_max_request_rate: int = Field(default=500, ge=1)


class McpConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    allow_run: bool = False
    allow_profile: bool = False
    max_output_bytes: int = Field(default=65536, ge=1024)
    tool_timeout_seconds: int = Field(default=120, ge=1)


class CaliperConfig(BaseModel):
    """Top-level configuration model for schema 1.7."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.7"] = "1.7"
    project: ProjectConfig = Field(default_factory=ProjectConfig)
    platform: PlatformConfig = Field(default_factory=PlatformConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    benchmarking: BenchmarkingConfig = Field(default_factory=BenchmarkingConfig)
    profiling: ProfilingConfig = Field(default_factory=ProfilingConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    regression: RegressionConfig = Field(default_factory=RegressionConfig)
    optimisation: OptimisationConfig = Field(default_factory=OptimisationConfig)
    reporting: ReportingConfig = Field(default_factory=ReportingConfig)
    mcp: McpConfig = Field(default_factory=McpConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
