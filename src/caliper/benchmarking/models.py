"""Benchmark definitions, runs, summaries, raw samples, and baseline models (schema 1.0)."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BenchmarkCategory(StrEnum):
    MICROBENCHMARK = "microbenchmark"
    FUNCTION = "function"
    COMPONENT = "component"
    END_TO_END = "end_to_end"
    STARTUP = "startup"
    MEMORY = "memory"
    THROUGHPUT = "throughput"
    LATENCY = "latency"
    IO = "io"
    GPU = "gpu"
    LOAD = "load"
    ARTIFACT = "artifact"


class BenchmarkAdapterName(StrEnum):
    GENERIC = "generic"
    PYTEST_BENCHMARK = "pytest-benchmark"
    PYPERF = "pyperf"
    CRITERION = "criterion"
    BENCHMARKJS = "benchmarkjs"
    NODE_PROTOCOL = "node-protocol"
    AUTOCANNON = "autocannon"
    K6 = "k6"
    LOCUST = "locust"
    JMH = "jmh"
    BENCHMARK_DOTNET = "benchmarkdotnet"
    GO_TEST_BENCH = "go-test-bench"
    GOOGLE_BENCHMARK = "google-benchmark"
    SIZE = "size"


class BenchmarkStatus(StrEnum):
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    INTERRUPTED = "interrupted"
    INSUFFICIENT_SAMPLES = "insufficient_samples"
    CORRECTNESS_FAILED = "correctness_failed"


class MetricDirection(StrEnum):
    LOWER_IS_BETTER = "lower_is_better"
    HIGHER_IS_BETTER = "higher_is_better"


class MetricSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    unit: str = Field(min_length=1)
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER
    deterministic: bool = False


class InputProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


class LoadTestSpec(BaseModel):
    """Definition fields specific to `category: load` benchmarks (G4, D-35/D-40)."""

    model_config = ConfigDict(extra="forbid")

    target_url: str = Field(min_length=1)
    server_command: list[str] | None = None
    ready_probe_url: str | None = None
    ready_probe_tcp_port: int | None = Field(default=None, ge=1, le=65535)
    startup_timeout_seconds: float = Field(default=15.0, gt=0.0)
    duration_seconds: int = Field(default=10, ge=1)
    virtual_users: int | None = Field(default=None, ge=1)
    rate: int | None = Field(default=None, ge=1)
    warmup_seconds: int = Field(default=0, ge=0)
    script: str | None = None
    thresholds: dict[str, float] = Field(default_factory=dict)


def default_load_metrics() -> list[MetricSpec]:
    """Canonical HTTP load-test metrics with explicit optimization directions."""
    return [
        MetricSpec(
            name="requests_per_second", unit="req/s", direction=MetricDirection.HIGHER_IS_BETTER
        ),
        MetricSpec(name="latency_p50_ms", unit="ms", direction=MetricDirection.LOWER_IS_BETTER),
        MetricSpec(name="latency_p90_ms", unit="ms", direction=MetricDirection.LOWER_IS_BETTER),
        MetricSpec(name="latency_p95_ms", unit="ms", direction=MetricDirection.LOWER_IS_BETTER),
        MetricSpec(name="latency_p99_ms", unit="ms", direction=MetricDirection.LOWER_IS_BETTER),
        MetricSpec(name="error_rate", unit="ratio", direction=MetricDirection.LOWER_IS_BETTER),
        MetricSpec(
            name="throughput_bytes_per_second",
            unit="B/s",
            direction=MetricDirection.HIGHER_IS_BETTER,
        ),
    ]


def _default_artifact_measures() -> list[Literal["size_bytes", "gzip_bytes", "file_count"]]:
    return ["size_bytes", "gzip_bytes", "file_count"]


class ArtifactSpec(BaseModel):
    """Definition entry for `adapter: size` artifact measurements (T3)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    path: str = Field(min_length=1)
    measure: list[Literal["size_bytes", "gzip_bytes", "file_count"]] = Field(
        default_factory=_default_artifact_measures
    )


class BenchmarkDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    name: str = Field(min_length=1, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,63}$")
    category: BenchmarkCategory = BenchmarkCategory.MICROBENCHMARK
    adapter: BenchmarkAdapterName = BenchmarkAdapterName.GENERIC
    command: list[str] = Field(min_length=1)
    working_dir: str = "."
    env: dict[str, str] = Field(default_factory=dict)
    timeout_seconds: int | None = Field(default=None, ge=1)
    warmup_iterations: int | None = Field(default=None, ge=0)
    measurement_iterations: int | None = Field(default=None, ge=1)
    minimum_samples: int | None = Field(default=None, ge=1)
    correctness_command: list[str] | None = None
    setup_command: list[str] | None = None
    build_command: list[str] | None = None
    suite: list[str] = Field(default_factory=list)
    metrics: list[MetricSpec] = Field(
        default_factory=lambda: [MetricSpec(name="duration_ms", unit="ms")]
    )
    process_metrics: list[str] = Field(default_factory=list)
    artifacts: list[ArtifactSpec] = Field(default_factory=list)
    inputs: list[InputProvenance] = Field(default_factory=list)
    load: LoadTestSpec | None = None

    @field_validator("command", "correctness_command")
    @classmethod
    def _non_empty_args(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and (not v or any(not part for part in v)):
            raise ValueError("Command argv list must contain non-empty strings.")
        return v

    def canonical_fingerprint(self) -> str:
        payload = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class SamplingValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: int = Field(ge=0)
    source: Literal["cli", "definition", "config", "default"]


class SamplingPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    warmup_iterations: SamplingValue
    measurement_iterations: SamplingValue
    minimum_samples: SamplingValue
    adapter_honor_mode: Literal["exact", "minimum", "unsupported"] = "exact"
    adapter_note: str | None = None


class ConfidenceInterval(BaseModel):
    model_config = ConfigDict(extra="forbid")

    level: float = 0.95
    lower: float
    upper: float
    method: str
    seed: int | None = None
    resamples: int | None = None


class PercentileValue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: float | None = None
    status: Literal[
        "computed", "insufficient_samples_for_percentile", "not_applicable_deterministic"
    ]
    min_required: int


class MetricSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    unit: str
    direction: MetricDirection
    count: int = Field(ge=0)
    deterministic: bool = False
    mean: float | None = None
    median: float | None = None
    stddev: float | None = None
    min: float | None = None
    max: float | None = None
    cv: float | None = None
    mad: float | None = None
    iqr: float | None = None
    p90: PercentileValue
    p95: PercentileValue
    p99: PercentileValue
    mean_ci: ConfidenceInterval | None = None
    median_ci: ConfidenceInterval | None = None
    outlier_indices: list[int] = Field(default_factory=list)
    outlier_values: list[float] = Field(default_factory=list)
    outlier_method: str = "tukey_1.5_iqr"
    note: str | None = None


class RawMetricSamples(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    benchmark_id: str
    metric: str
    unit: str
    clock: str = "time.perf_counter_ns"
    samples: list[float]
    warmup_samples: list[float] = Field(default_factory=list)


class ReliabilityFlag(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str
    severity: Literal["info", "warning", "blocking"]
    message: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class BenchmarkRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    project_id: str
    definition_name: str
    definition_fingerprint: str
    status: BenchmarkStatus
    sampling_plan: SamplingPlan
    environment_id: str
    started_at: datetime
    ended_at: datetime
    monotonic_duration_seconds: float = Field(ge=0.0)
    metric_refs: dict[str, str] = Field(default_factory=dict)
    summaries: dict[str, MetricSummary] = Field(default_factory=dict)
    reliability_flags: list[ReliabilityFlag] = Field(default_factory=list)
    correctness_status: str | None = None
    tool_versions: dict[str, str] = Field(default_factory=dict)
    adapter_metadata: dict[str, Any] = Field(default_factory=dict)
    calibration_group_id: str | None = None
    ab_group_id: str | None = None
    side: Literal["A", "B"] | None = None
    ref: str | None = None


class BaselineRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    project_id: str
    benchmark_name: str
    benchmark_id: str
    label: str | None = None
    created_at: datetime
    supersedes: str | None = None
    sampling_plan: SamplingPlan
    environment_id: str
    raw_hashes: dict[str, str]
    definition_fingerprint: str
