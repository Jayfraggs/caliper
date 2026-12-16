"""Guided optimisation experiment lifecycle, gates, risk, Git state, and store (L8)."""

from caliper.experiments.git_state import capture_git_change_state, capture_git_start_state
from caliper.experiments.models import (
    EXPERIMENT_SCHEMA_VERSION,
    ApprovalRecord,
    ChangeType,
    CorrectnessResult,
    ExperimentDecision,
    ExperimentRecord,
    ExperimentState,
    GitState,
    TransitionEntry,
)
from caliper.experiments.risk import (
    classify_change_type,
    higher_tier,
    inspect_diff_escalations,
)
from caliper.experiments.state_machine import (
    ALLOWED_TRANSITIONS,
    GateViolationError,
    IllegalTransitionError,
    attach_approval,
    attach_correctness,
    attach_git_state,
    legal_next_states,
    transition_experiment,
    validate_decision,
)
from caliper.experiments.store import (
    HISTORICAL_DISCLAIMER,
    ExperimentStore,
    HistoricalAttempt,
)

__all__ = [
    "ALLOWED_TRANSITIONS",
    "EXPERIMENT_SCHEMA_VERSION",
    "HISTORICAL_DISCLAIMER",
    "ApprovalRecord",
    "ChangeType",
    "CorrectnessResult",
    "ExperimentDecision",
    "ExperimentRecord",
    "ExperimentState",
    "ExperimentStore",
    "GateViolationError",
    "GitState",
    "HistoricalAttempt",
    "IllegalTransitionError",
    "TransitionEntry",
    "attach_approval",
    "attach_correctness",
    "attach_git_state",
    "capture_git_change_state",
    "capture_git_start_state",
    "classify_change_type",
    "higher_tier",
    "inspect_diff_escalations",
    "legal_next_states",
    "transition_experiment",
    "validate_decision",
]
