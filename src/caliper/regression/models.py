"""Data models for performance budgets and regression evaluation."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, model_validator

from caliper.benchmarking.models import MetricDirection
from caliper.utils import generate_id

REGRESSION_SCHEMA_VERSION: Literal["1.0"] = "1.0"


class Verdict(StrEnum):
    """Regression evaluation verdict."""

    BLOCKED = "BLOCKED"
    INCONCLUSIVE = "INCONCLUSIVE"
    FAIL = "FAIL"
    WARNING = "WARNING"
    PASS = "PASS"


class VerdictConfidence(StrEnum):
    """Confidence level attached to a regression verdict."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RegressionPolicy(StrEnum):
    """Policy controlling how verdicts map to exit codes."""

    WARNING = "warning"
    FAIL = "fail"
    STRICT = "strict"


class ChangeInterval(BaseModel):
    """Two-sample bootstrap interval for worsening relative to baseline."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    lower_pct: float
    point_pct: float
    upper_pct: float
    confidence_level: float = Field(gt=0.0, lt=1.0)
    iterations: int = Field(ge=100)
    seed: int


class PerformanceBudget(BaseModel):
    """A performance regression threshold for a benchmark and metric."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    benchmark: str = Field(min_length=1)
    metric: str = Field(min_length=1)
    direction: MetricDirection | None = None
    warning_pct: float = Field(
        ge=0.0,
        validation_alias=AliasChoices("warning_pct", "warning_threshold_percent"),
    )
    failure_pct: float = Field(
        ge=0.0,
        validation_alias=AliasChoices("failure_pct", "failure_threshold_percent"),
    )
    min_samples: int = Field(
        default=20,
        ge=2,
        validation_alias=AliasChoices("min_samples", "minimum_samples"),
    )
    confidence: float | None = Field(default=None, gt=0.0, lt=1.0)

    @model_validator(mode="after")
    def _validate_thresholds(self) -> PerformanceBudget:
        if self.warning_pct > self.failure_pct:
            raise ValueError(
                f"warning_pct ({self.warning_pct}) must be <= failure_pct ({self.failure_pct})"
            )
        return self


class BudgetsFile(BaseModel):
    """Parsed `.caliper/budgets.yaml` document."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: str = "1.0"
    performance_budgets: list[PerformanceBudget] = Field(default_factory=list)


class RegressionResult(BaseModel):
    """Full schema-versioned regression comparison result."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = REGRESSION_SCHEMA_VERSION
    comparison_id: str = Field(default_factory=lambda: generate_id("cmp"))
    benchmark: str
    metric: str
    direction: MetricDirection
    baseline_id: str
    candidate_id: str
    baseline_median: float
    candidate_median: float
    baseline_samples: int = Field(ge=0)
    candidate_samples: int = Field(ge=0)
    worsening_pct: float | None = None
    interval: ChangeInterval | None = None
    budget: PerformanceBudget | None = None
    environment_comparability: str
    verdict: Verdict
    confidence: VerdictConfidence
    reasons: list[str] = Field(default_factory=list)
    evaluated_at: datetime
