"""Analysis models separating observed facts from hypotheses and bottleneck rankings."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ANALYSIS_SCHEMA_VERSION: Literal["1.0"] = "1.0"


class FactorContribution(BaseModel):
    """Transparent per-factor contribution to a bottleneck's total score."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    factor: str
    raw_value: float = Field(ge=0.0, le=1.0)
    weight: float = Field(ge=0.0, le=1.0)
    weighted_score: float = Field(ge=0.0, le=1.0)
    explanation: str


class RankedBottleneck(BaseModel):
    """A deterministically ranked bottleneck with explicit factor breakdown."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rank: int = Field(ge=1)
    name: str
    location: str | None = None
    total_score: float = Field(ge=0.0, le=1.0)
    factors: list[FactorContribution]
    observed_facts: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)


class AnalysisFinding(BaseModel):
    """Structured analysis finding explicitly splitting facts from hypotheses."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1.0"] = ANALYSIS_SCHEMA_VERSION
    profile_id: str | None = None
    target: str
    observed_facts: list[str] = Field(default_factory=list)
    inferences: list[str] = Field(default_factory=list)
    hypotheses: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)
    evidence_refs: list[str] = Field(default_factory=list)
    ranked_bottlenecks: list[RankedBottleneck] = Field(default_factory=list)
