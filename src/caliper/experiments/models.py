"""Experiment lifecycle data models (schema 1.0, L8)."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from caliper.regression.models import Verdict
from caliper.safety.policy import RiskTier

EXPERIMENT_SCHEMA_VERSION: Literal["1.0"] = "1.0"


class ExperimentState(StrEnum):
    """Mandatory lifecycle stages for a guided optimisation experiment."""

    IDENTIFIED = "identified"
    BASELINED = "baselined"
    HYPOTHESISED = "hypothesised"
    PROPOSED = "proposed"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    DENIED = "denied"
    APPLIED = "applied"
    CORRECTNESS_CHECKED = "correctness_checked"
    CANDIDATE_BENCHMARKED = "candidate_benchmarked"
    COMPARED = "compared"
    DECIDED = "decided"
    RECORDED = "recorded"
    ABORTED = "aborted"
    BLOCKED = "blocked"


class ChangeType(StrEnum):
    """Declared change category used for initial risk classification."""

    LOCAL_ALGORITHM = "local-algorithm"
    ALLOCATION_REDUCTION = "allocation-reduction"
    CACHING = "caching"
    CONCURRENCY = "concurrency"
    DEPENDENCY = "dependency"
    NUMERIC_PRECISION = "numeric-precision"
    DB_ACCESS = "db-access"
    SCHEMA = "schema"
    INFRASTRUCTURE = "infrastructure"
    SECURITY_RELEVANT = "security-relevant"
    PUBLIC_API = "public-api"
    TEST_OR_VALIDATION_CHANGE = "test-or-validation-change"
    OTHER = "other"


class ExperimentDecision(StrEnum):
    """Final decision on an optimisation candidate."""

    KEEP = "keep"
    REVERT = "revert"
    REVISE = "revise"
    INCONCLUSIVE = "inconclusive"
    REJECTED = "rejected"
    BLOCKED = "blocked"


class ApprovalRecord(BaseModel):
    """Append-only approval or denial record."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    who: str
    when: datetime
    scope: str
    tier: RiskTier
    approved: bool
    note: str = ""


class CorrectnessResult(BaseModel):
    """Correctness verification result recorded before candidate benchmarking."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    command: list[str]
    passed: bool
    exit_code: int
    output_ref: str | None = None


class GitState(BaseModel):
    """Captured Git or hash-based change state (Caliper never mutates Git)."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    git_available: bool
    branch: str | None = None
    start_commit: str | None = None
    dirty_at_start: bool = False
    dirty_acknowledged: bool = False
    changed_files: list[str] = Field(default_factory=list)
    candidate_commit: str | None = None
    diff_hash: str | None = None
    file_hashes: dict[str, str] = Field(default_factory=dict)
    revert_safety: Literal["safe", "dirty_at_start", "unknown"] = "unknown"
    revert_command_text: str | None = None


class TransitionEntry(BaseModel):
    """Immutable state-machine transition log entry."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    from_state: ExperimentState
    to_state: ExperimentState
    timestamp: datetime
    reason: str
    actor: str = "caliper"


class ExperimentRecord(BaseModel):
    """Persisted guided-optimisation experiment record (schema 1.0)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = EXPERIMENT_SCHEMA_VERSION
    id: str
    project_id: str
    benchmark_name: str
    title: str
    state: ExperimentState = ExperimentState.IDENTIFIED
    hypothesis: str | None = None
    benefit_estimate: str | None = None
    risk_assessment: str | None = None
    tier: RiskTier = RiskTier.GREEN
    change_type: ChangeType = ChangeType.OTHER
    approvals: list[ApprovalRecord] = Field(default_factory=list)
    baseline_id: str | None = None
    baseline_benchmark_id: str | None = None
    candidate_benchmark_id: str | None = None
    comparison_id: str | None = None
    correctness: CorrectnessResult | None = None
    changed_files: list[str] = Field(default_factory=list)
    declared_scope: list[str] = Field(default_factory=list)
    git: GitState | None = None
    recovery_plan: str | None = None
    decision: ExperimentDecision | None = None
    decision_reason: str | None = None
    performance_verdict: Verdict | None = None
    escalation_flags: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    transitions: list[TransitionEntry] = Field(default_factory=list)
