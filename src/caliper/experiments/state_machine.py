"""Enforceable experiment lifecycle state machine and hard gates (L8)."""

from __future__ import annotations

from caliper.benchmarking.models import BenchmarkRun, BenchmarkStatus
from caliper.experiments.models import (
    ApprovalRecord,
    CorrectnessResult,
    ExperimentDecision,
    ExperimentRecord,
    ExperimentState,
    GitState,
    TransitionEntry,
)
from caliper.regression.models import Verdict
from caliper.safety.policy import RiskTier
from caliper.utils import utc_now

ALLOWED_TRANSITIONS: dict[ExperimentState, frozenset[ExperimentState]] = {
    ExperimentState.IDENTIFIED: frozenset(
        {ExperimentState.BASELINED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.BASELINED: frozenset(
        {ExperimentState.HYPOTHESISED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.HYPOTHESISED: frozenset(
        {ExperimentState.PROPOSED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.PROPOSED: frozenset(
        {
            ExperimentState.AWAITING_APPROVAL,
            ExperimentState.APPLIED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
    ),
    ExperimentState.AWAITING_APPROVAL: frozenset(
        {
            ExperimentState.APPROVED,
            ExperimentState.DENIED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
    ),
    ExperimentState.APPROVED: frozenset(
        {ExperimentState.APPLIED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.DENIED: frozenset(
        {ExperimentState.DECIDED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.APPLIED: frozenset(
        {
            ExperimentState.CORRECTNESS_CHECKED,
            ExperimentState.CANDIDATE_BENCHMARKED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
    ),
    ExperimentState.CORRECTNESS_CHECKED: frozenset(
        {
            ExperimentState.CANDIDATE_BENCHMARKED,
            ExperimentState.DECIDED,
            ExperimentState.ABORTED,
            ExperimentState.BLOCKED,
        }
    ),
    ExperimentState.CANDIDATE_BENCHMARKED: frozenset(
        {ExperimentState.COMPARED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.COMPARED: frozenset(
        {ExperimentState.DECIDED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.DECIDED: frozenset(
        {ExperimentState.RECORDED, ExperimentState.ABORTED, ExperimentState.BLOCKED}
    ),
    ExperimentState.RECORDED: frozenset(),
    ExperimentState.ABORTED: frozenset(),
    ExperimentState.BLOCKED: frozenset(),
}


class IllegalTransitionError(ValueError):
    """Raised when a state transition is not permitted by the lifecycle table."""


class GateViolationError(ValueError):
    """Raised when an experiment hard gate is violated."""

    def __init__(self, message: str, *, safety_related: bool = True) -> None:
        super().__init__(message)
        self.safety_related = safety_related


def legal_next_states(record: ExperimentRecord) -> list[ExperimentState]:
    """Return sorted legal next states from the current state."""
    return sorted(ALLOWED_TRANSITIONS[record.state], key=lambda s: s.value)


def _has_matching_approval(record: ExperimentRecord) -> bool:
    return any(a.approved and a.tier == record.tier for a in record.approvals)


def transition_experiment(
    record: ExperimentRecord,
    to_state: ExperimentState,
    *,
    reason: str,
    actor: str = "caliper",
    require_baseline: bool = True,
    require_correctness_tests: bool = True,
    candidate_run: BenchmarkRun | None = None,
    baseline_run: BenchmarkRun | None = None,
) -> ExperimentRecord:
    """Validate transition & hard gates, returning an updated ExperimentRecord."""
    from_state = record.state
    if to_state not in ALLOWED_TRANSITIONS[from_state]:
        raise IllegalTransitionError(
            f"Illegal transition {from_state.value} -> {to_state.value} "
            f"(allowed: {[s.value for s in legal_next_states(record)]})."
        )

    # Gate 1: Baseline required before hypothesis/proposal
    if (
        to_state in (ExperimentState.BASELINED, ExperimentState.HYPOTHESISED)
        and require_baseline
        and (not record.baseline_id or not record.baseline_benchmark_id)
    ):
        raise GateViolationError(
            "Hard gate 1: experiment requires an attached baseline before proceeding.",
            safety_related=False,
        )

    # Gate 4: AMBER/RED cannot reach APPLIED without matching approval
    if to_state == ExperimentState.APPLIED:
        if record.tier in (RiskTier.AMBER, RiskTier.RED) and not _has_matching_approval(record):
            raise GateViolationError(
                f"Hard gate 4: {record.tier.value} experiment requires explicit approval "
                "before applying changes.",
                safety_related=True,
            )
        if record.git is not None:
            if record.git.dirty_at_start and not record.git.dirty_acknowledged:
                raise GateViolationError(
                    "Working tree was dirty at experiment start; acknowledge before applying.",
                    safety_related=True,
                )
            if record.git.revert_safety == "unknown" and not (
                record.recovery_plan and record.recovery_plan.strip()
            ):
                raise GateViolationError(
                    "Revert safety is 'unknown' (no Git); a written recovery_plan is required.",
                    safety_related=True,
                )

    # Gate 2: No candidate_benchmarked before correctness_checked passed
    if (
        to_state == ExperimentState.CANDIDATE_BENCHMARKED
        and require_correctness_tests
        and (record.correctness is None or not record.correctness.passed)
    ):
        raise GateViolationError(
            "Hard gate 2: correctness check must pass before candidate benchmarking.",
            safety_related=False,
        )

    # Gate 5: Definition fingerprint must match between baseline and candidate
    if (
        to_state == ExperimentState.COMPARED
        and baseline_run is not None
        and candidate_run is not None
        and baseline_run.definition_fingerprint != candidate_run.definition_fingerprint
    ):
        raise GateViolationError(
            "Hard gate 5: benchmark definition fingerprint changed between baseline "
            f"({baseline_run.definition_fingerprint[:12]}) and candidate "
            f"({candidate_run.definition_fingerprint[:12]}).",
            safety_related=True,
        )

    now = utc_now()
    entry = TransitionEntry(
        from_state=from_state,
        to_state=to_state,
        timestamp=now,
        reason=reason,
        actor=actor,
    )
    return record.model_copy(
        update={
            "state": to_state,
            "updated_at": now,
            "transitions": [*record.transitions, entry],
        }
    )


def validate_decision(
    record: ExperimentRecord,
    decision: ExperimentDecision,
    *,
    candidate_run: BenchmarkRun | None = None,
    require_correctness_tests: bool = True,
) -> None:
    """Enforce hard gate 3 on experiment decisions."""
    if decision == ExperimentDecision.KEEP:
        if require_correctness_tests and (
            record.correctness is None or not record.correctness.passed
        ):
            raise GateViolationError(
                "Hard gate 3: 'keep' requires passing correctness check.",
                safety_related=False,
            )
        if not record.candidate_benchmark_id:
            raise GateViolationError(
                "Hard gate 3: 'keep' requires a completed candidate benchmark run.",
                safety_related=False,
            )
        if candidate_run is not None and candidate_run.status != BenchmarkStatus.COMPLETED:
            raise GateViolationError(
                f"Hard gate 3: 'keep' requires candidate status 'completed', "
                f"got '{candidate_run.status.value}'.",
                safety_related=False,
            )
        if not record.comparison_id or record.performance_verdict is None:
            raise GateViolationError(
                "Hard gate 3: 'keep' requires a completed P6 comparison verdict.",
                safety_related=False,
            )
        if record.performance_verdict in (
            Verdict.FAIL,
            Verdict.INCONCLUSIVE,
            Verdict.BLOCKED,
        ):
            raise GateViolationError(
                f"Hard gate 3: cannot 'keep' when performance verdict is "
                f"'{record.performance_verdict.value}'.",
                safety_related=False,
            )

    if record.performance_verdict == Verdict.INCONCLUSIVE:
        allowed_inconclusive = {
            ExperimentDecision.INCONCLUSIVE,
            ExperimentDecision.REVISE,
            ExperimentDecision.REVERT,
            ExperimentDecision.REJECTED,
        }
        if decision not in allowed_inconclusive:
            raise GateViolationError(
                "An INCONCLUSIVE comparison can only be decided as "
                "inconclusive, revise, revert, or rejected.",
                safety_related=False,
            )


def attach_approval(
    record: ExperimentRecord,
    approval: ApprovalRecord,
) -> ExperimentRecord:
    """Append an immutable approval/denial record and transition state."""
    updated = record.model_copy(update={"approvals": [*record.approvals, approval]})
    target = ExperimentState.APPROVED if approval.approved else ExperimentState.DENIED
    return transition_experiment(
        updated,
        target,
        reason=approval.note
        or f"{'Approved' if approval.approved else 'Denied'} by {approval.who}",
        actor=approval.who,
    )


def attach_correctness(
    record: ExperimentRecord,
    correctness: CorrectnessResult,
) -> ExperimentRecord:
    """Attach correctness result and transition to CORRECTNESS_CHECKED."""
    updated = record.model_copy(update={"correctness": correctness})
    return transition_experiment(
        updated,
        ExperimentState.CORRECTNESS_CHECKED,
        reason=f"Correctness {'passed' if correctness.passed else 'failed'} "
        f"(exit={correctness.exit_code}).",
    )


def attach_git_state(
    record: ExperimentRecord,
    git_state: GitState,
    *,
    tier: RiskTier | None = None,
    escalation_flags: list[str] | None = None,
    warnings: list[str] | None = None,
) -> ExperimentRecord:
    """Update Git state, changed files, and any risk escalations."""
    updates: dict[str, object] = {
        "git": git_state,
        "changed_files": git_state.changed_files,
        "updated_at": utc_now(),
    }
    if tier is not None:
        updates["tier"] = tier
    if escalation_flags is not None:
        updates["escalation_flags"] = escalation_flags
    if warnings is not None:
        updates["warnings"] = warnings
    return record.model_copy(update=updates)
