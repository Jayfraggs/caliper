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


class BenchmarkAdapterName(StrEnum):
    GENERIC = "generic"
    PYTEST_BENCHMARK = "pytest-benchmark"
    PYPERF = "pyperf"
    CRITERION = "criterion"
    BENCHMARKJS = "benchmarkjs"
    NODE_PROTOCOL = "node-protocol"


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


class InputProvenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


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
    suite: list[str] = Field(default_factory=list)
    metrics: list[MetricSpec] = Field(
        default_factory=lambda: [MetricSpec(name="duration_ms", unit="ms")]
    )
    inputs: list[InputProvenance] = Field(default_factory=list)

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
    status: Literal["computed", "insufficient_samples_for_percentile"]
    min_required: int


class MetricSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    unit: str
    direction: MetricDirection
    count: int = Field(ge=0)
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
