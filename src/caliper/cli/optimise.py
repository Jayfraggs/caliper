"""`caliper optimise` CLI sub-app for guided optimisation experiments (L9)."""

from __future__ import annotations

import getpass
from pathlib import Path
from typing import Annotated

import typer

from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkExecutor,
    BenchmarkStore,
    load_definition,
)
from caliper.cli.support import (
    OPTIMISE_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
    resolve_project_id,
)
from caliper.config import CaliperConfig
from caliper.environment import EnvironmentComparison, EnvironmentRecord, compare_environments
from caliper.execution import CommandRunner, ExecutionClassification
from caliper.experiments import (
    HISTORICAL_DISCLAIMER,
    ApprovalRecord,
    ChangeType,
    CorrectnessResult,
    ExperimentDecision,
    ExperimentRecord,
    ExperimentState,
    ExperimentStore,
    GateViolationError,
    IllegalTransitionError,
    attach_approval,
    attach_correctness,
    attach_git_state,
    capture_git_change_state,
    capture_git_start_state,
    classify_change_type,
    higher_tier,
    inspect_diff_escalations,
    legal_next_states,
    transition_experiment,
    validate_decision,
)
from caliper.models import ExitCode
from caliper.regression import (
    evaluate_regression,
    load_budgets,
    load_budgets_if_present,
    resolve_budget,
)
from caliper.safety import ActionKind, RiskTier, SafetyAction, SafetyBlockedError, SafetyPolicy
from caliper.storage import JsonStorage, StorageError
from caliper.utils import generate_id, utc_now

optimise_app = typer.Typer(
    name="optimise",
    help="Guided optimisation experiment lifecycle, gates, and approvals.",
    invoke_without_command=True,
)


def _stores(
    project_root: Path, cfg: CaliperConfig
) -> tuple[JsonStorage, ExperimentStore, BenchmarkStore]:
    storage = JsonStorage(project_root / cfg.storage.directory)
    return storage, ExperimentStore(storage), BenchmarkStore(storage)


def _load_definition_by_name(
    project_root: Path, caliper_dir_name: str, name: str
) -> BenchmarkDefinition | None:
    defs_dir = project_root / caliper_dir_name / "benchmarks" / "definitions"
    if not defs_dir.is_dir():
        return None
    for p in sorted(defs_dir.glob("*.yaml")) + sorted(defs_dir.glob("*.yml")):
        defn = load_definition(p)
        if defn.name == name:
            return defn
    return None


def _emit_exp(
    command: str,
    record: ExperimentRecord,
    *,
    json_out: bool,
    extra: dict[str, object] | None = None,
) -> None:
    next_states = [s.value for s in legal_next_states(record)]
    if json_out:
        payload: dict[str, object] = {
            "schema": OPTIMISE_JSON_SCHEMA,
            "command": f"optimise.{command}",
            "experiment": record.model_dump(mode="json"),
            "legal_next_states": next_states,
        }
        if extra:
            payload.update(extra)
        emit_json(payload)
        return
    typer.echo(
        f"Experiment {record.id} [{record.state.value}] "
        f"(tier={record.tier.value}, benchmark={record.benchmark_name}): {record.title}"
    )
    typer.echo(
        f"  Allowed next states: {', '.join(next_states) if next_states else 'none (terminal)'}"
    )


def _fail_exit(msg: str, code: ExitCode, *, json_out: bool) -> typer.Exit:
    if json_out:
        emit_json(
            {"schema": OPTIMISE_JSON_SCHEMA, "ok": False, "error": msg, "exit_code": int(code)}
        )
    else:
        typer.echo(msg, err=True)
    return typer.Exit(code=int(code))


def _handle_gate_error(
    exc: GateViolationError | IllegalTransitionError, *, json_out: bool
) -> typer.Exit:
    if isinstance(exc, GateViolationError) and exc.safety_related:
        return _fail_exit(str(exc), ExitCode.SAFETY_BLOCKED, json_out=json_out)
    return _fail_exit(str(exc), ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE, json_out=json_out)


@optimise_app.callback(invoke_without_command=True)
def optimise_main(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show active experiments and legal next actions."""
    if ctx.invoked_subcommand is not None:
        return
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    active = exp_store.active_experiments()
    if json_out:
        emit_json(
            {
                "schema": OPTIMISE_JSON_SCHEMA,
                "command": "optimise.status",
                "active": [
                    {
                        "experiment": r.model_dump(mode="json"),
                        "legal_next_states": [s.value for s in legal_next_states(r)],
                    }
                    for r in active
                ],
            }
        )
        return
    if not active:
        typer.echo(
            "No active experiments. Run `caliper optimise start --benchmark NAME --title TITLE`."
        )
        return
    for r in active:
        _emit_exp("status", r, json_out=False)


@optimise_app.command("start")
def start_cmd(
    ctx: typer.Context,
    benchmark: Annotated[str, typer.Option("--benchmark", help="Target benchmark name.")],
    title: Annotated[str, typer.Option("--title", help="Short experiment title.")],
    files: Annotated[
        list[str] | None, typer.Option("--file", help="Expected files to touch.")
    ] = None,
    ack_dirty: Annotated[
        bool, typer.Option("--ack-dirty", help="Acknowledge dirty Git working tree at start.")
    ] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Start a new guided optimisation experiment and surface prior failures."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    project_id = resolve_project_id(state.project_root, cfg)

    prior = exp_store.find_prior_failures(benchmark_name=benchmark, title=title, files=files)
    git_start = capture_git_start_state(state.project_root)
    if git_start.dirty_at_start and ack_dirty:
        git_start = git_start.model_copy(update={"dirty_acknowledged": True})

    now = utc_now()
    rec = ExperimentRecord(
        id=generate_id("exp"),
        project_id=project_id,
        benchmark_name=benchmark,
        title=title,
        changed_files=list(files or []),
        git=git_start,
        warnings=(
            ["Git working tree was dirty at start; pass --ack-dirty before applying changes."]
            if git_start.dirty_at_start and not git_start.dirty_acknowledged
            else []
        ),
        created_at=now,
        updated_at=now,
    )

    prior_dicts = [
        {
            "experiment_id": h.experiment_id,
            "title": h.title,
            "state": h.state,
            "decision": h.decision,
            "reason": h.reason,
            "match_reasons": list(h.match_reasons),
        }
        for h in prior
    ]

    if dry_run:
        _emit_exp(
            "start",
            rec,
            json_out=json_out,
            extra={
                "dry_run": True,
                "historical_disclaimer": HISTORICAL_DISCLAIMER,
                "prior_failures": prior_dicts,
            },
        )
        return

    exp_store.save(rec, event="experiment_started")
    if not json_out and prior:
        typer.echo(f"Prior related failures/inconclusive attempts ({HISTORICAL_DISCLAIMER}):")
        for h in prior:
            typer.echo(
                f"  - {h.experiment_id} ({h.title}): state={h.state}, "
                f"decision={h.decision}, matched={'; '.join(h.match_reasons)}"
            )
    _emit_exp(
        "start",
        rec,
        json_out=json_out,
        extra={"historical_disclaimer": HISTORICAL_DISCLAIMER, "prior_failures": prior_dicts},
    )


@optimise_app.command("status")
@optimise_app.command("list")
def list_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List all recorded experiments."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    records = exp_store.list_all()
    if json_out:
        emit_json(
            {
                "schema": OPTIMISE_JSON_SCHEMA,
                "command": "optimise.list",
                "experiments": [r.model_dump(mode="json") for r in records],
            }
        )
        return
    if not records:
        typer.echo("No experiments recorded.")
        return
    for r in records:
        _emit_exp("list", r, json_out=False)


@optimise_app.command("show")
def show_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show details of an experiment."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
    except StorageError as exc:
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc
    _emit_exp("show", rec, json_out=json_out)


@optimise_app.command("baseline")
def baseline_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    baseline_id: Annotated[
        str | None,
        typer.Option("--baseline-id", help="Explicit baseline ID (defaults to current)."),
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Attach a baseline to an experiment."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, bench_store = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        if baseline_id is not None:
            bpath = bench_store.baseline_dir(rec.benchmark_name) / f"{baseline_id}.json"
            if not bpath.is_file():
                raise StorageError(
                    f"Baseline '{baseline_id}' not found for '{rec.benchmark_name}'."
                )
            from caliper.benchmarking import BaselineRecord

            base = BaselineRecord.model_validate(bench_store.storage.read_json(bpath))
        else:
            cur_base = bench_store.get_current_baseline(rec.benchmark_name)
            if cur_base is None:
                raise StorageError(f"No current baseline for '{rec.benchmark_name}'.")
            base = cur_base
        updated = rec.model_copy(
            update={"baseline_id": base.id, "baseline_benchmark_id": base.benchmark_id}
        )
        updated = transition_experiment(
            updated,
            ExperimentState.BASELINED,
            reason=f"Attached baseline {base.id} (run={base.benchmark_id}).",
            require_baseline=cfg.optimisation.require_baseline,
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(
            str(exc), ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE, json_out=json_out
        ) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_baselined")
    _emit_exp("baseline", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("hypothesis")
def hypothesis_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    hypothesis: Annotated[
        str, typer.Option("--hypothesis", help="Specific falsifiable hypothesis.")
    ],
    benefit: Annotated[str, typer.Option("--benefit", help="Expected benefit estimate.")] = "",
    risk: Annotated[str, typer.Option("--risk", help="Risk assessment.")] = "",
    change_type: Annotated[
        str, typer.Option("--change-type", help="Declared change type.")
    ] = ChangeType.LOCAL_ALGORITHM.value,
    scope: Annotated[
        list[str] | None, typer.Option("--scope", help="Declared file/dir scope.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Record hypothesis and initial risk classification."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        try:
            ct = ChangeType(change_type)
        except ValueError:
            ct = ChangeType.OTHER
        tier = classify_change_type(change_type)
        updated = rec.model_copy(
            update={
                "hypothesis": hypothesis,
                "benefit_estimate": benefit or None,
                "risk_assessment": risk or None,
                "change_type": ct,
                "tier": tier,
                "declared_scope": list(scope or []),
            }
        )
        updated = transition_experiment(
            updated,
            ExperimentState.HYPOTHESISED,
            reason=f"Recorded hypothesis (change_type={ct.value}, tier={tier.value}).",
            require_baseline=cfg.optimisation.require_baseline,
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_hypothesised")
    _emit_exp("hypothesis", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("propose")
def propose_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    recovery_plan: Annotated[
        str | None, typer.Option("--recovery-plan", help="Written recovery plan if no Git.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Propose the change; AMBER/RED changes move to awaiting_approval."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        if recovery_plan is not None:
            rec = rec.model_copy(update={"recovery_plan": recovery_plan})
        updated = transition_experiment(
            rec,
            ExperimentState.PROPOSED,
            reason=f"Proposed change (tier={rec.tier.value}).",
        )
        if updated.tier in (RiskTier.AMBER, RiskTier.RED):
            updated = transition_experiment(
                updated,
                ExperimentState.AWAITING_APPROVAL,
                reason=f"{updated.tier.value} tier requires explicit approval.",
            )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_proposed")
    _emit_exp("propose", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("approve")
def approve_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    who: Annotated[str | None, typer.Option("--who", help="Approver identity.")] = None,
    note: Annotated[str, typer.Option("--note", help="Approval note.")] = "",
    interactive: Annotated[
        bool, typer.Option("--interactive", help="Prompt interactively for approval.")
    ] = False,
    approval_token: Annotated[
        str | None, typer.Option("--token", help="Explicit approval scope token.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Approve an AMBER/RED experiment via SafetyPolicy (non-interactive defaults to deny)."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        if rec.state == ExperimentState.PROPOSED:
            rec = transition_experiment(
                rec,
                ExperimentState.AWAITING_APPROVAL,
                reason="Entering approval checkpoint.",
            )
        policy = SafetyPolicy(
            cfg.safety,
            storage=storage,
            history_path=storage.root / "history" / "events.jsonl",
        )
        kind = (
            ActionKind.MODIFY_DEPENDENCY
            if rec.change_type == ChangeType.DEPENDENCY
            else ActionKind.DESTRUCTIVE_OPERATION
            if rec.tier == RiskTier.RED
            else ActionKind.WRITE_FILE
        )
        action = SafetyAction(
            kind=kind,
            target=f"experiment:{rec.id}",
            detail=rec.title,
            reversible=(rec.tier == RiskTier.GREEN),
            approval_token=approval_token,
        )
        actor = who or getpass.getuser()
        policy.enforce(action, interactive=interactive, actor=actor)
        updated = attach_approval(
            rec,
            ApprovalRecord(
                who=actor,
                when=utc_now(),
                scope=action.scope,
                tier=rec.tier,
                approved=True,
                note=note or "Approved via SafetyPolicy.",
            ),
        )
    except SafetyBlockedError as exc:
        raise _fail_exit(str(exc), ExitCode.SAFETY_BLOCKED, json_out=json_out) from exc
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_approved")
    _emit_exp("approve", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("deny")
def deny_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    who: Annotated[str | None, typer.Option("--who", help="Reviewer identity.")] = None,
    note: Annotated[str, typer.Option("--note", help="Denial reason.")] = "Denied",
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Deny an experiment at the approval checkpoint."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        if rec.state == ExperimentState.PROPOSED:
            rec = transition_experiment(
                rec,
                ExperimentState.AWAITING_APPROVAL,
                reason="Entering approval checkpoint.",
            )
        actor = who or getpass.getuser()
        updated = attach_approval(
            rec,
            ApprovalRecord(
                who=actor,
                when=utc_now(),
                scope=f"experiment:{rec.id}",
                tier=rec.tier,
                approved=False,
                note=note,
            ),
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_denied")
    _emit_exp("deny", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("record-change")
def record_change_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    files: Annotated[list[str] | None, typer.Option("--file", help="Changed file paths.")] = None,
    recovery_plan: Annotated[
        str | None, typer.Option("--recovery-plan", help="Written recovery plan when no Git.")
    ] = None,
    ack_dirty: Annotated[
        bool, typer.Option("--ack-dirty", help="Acknowledge dirty tree at start.")
    ] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Capture Git diff/hashes, run diff escalation checks, and mark change applied."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        start_git = rec.git or capture_git_start_state(state.project_root)
        if ack_dirty and start_git.dirty_at_start:
            start_git = start_git.model_copy(update={"dirty_acknowledged": True})
        if recovery_plan is not None:
            rec = rec.model_copy(update={"recovery_plan": recovery_plan})

        git_state, diff_text = capture_git_change_state(
            state.project_root,
            start_git,
            changed_files=files or rec.changed_files,
        )
        esc_tier, flags, warnings = inspect_diff_escalations(
            git_state.changed_files,
            diff_text,
            declared_scope=rec.declared_scope,
            sensitive_patterns=cfg.optimisation.sensitive_file_patterns,
        )
        new_tier = higher_tier(rec.tier, esc_tier)
        updated = attach_git_state(
            rec,
            git_state,
            tier=new_tier,
            escalation_flags=sorted(set(rec.escalation_flags) | set(flags)),
            warnings=sorted(set(rec.warnings) | set(warnings)),
        )
        updated = transition_experiment(
            updated,
            ExperimentState.APPLIED,
            reason=(
                f"Recorded change ({len(git_state.changed_files)} file(s), tier={new_tier.value})."
            ),
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_applied")
    _emit_exp("record-change", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("check")
def check_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    command: Annotated[
        list[str] | None, typer.Option("--command", help="Correctness command argv.")
    ] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without executing.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Run correctness verification command via CommandRunner and save output."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        argv = list(command) if command else None
        if argv is None:
            defn = _load_definition_by_name(
                state.project_root, cfg.storage.directory, rec.benchmark_name
            )
            if defn is not None and defn.correctness_command:
                argv = list(defn.correctness_command)
        if not argv:
            raise GateViolationError(
                "No correctness command provided (--command) or defined on benchmark.",
                safety_related=False,
            )
        if dry_run:
            _emit_exp(
                "check",
                rec,
                json_out=json_out,
                extra={"dry_run": True, "command_argv": argv},
            )
            return

        res = CommandRunner(state.project_root).run(
            argv, cwd=state.project_root, timeout_seconds=cfg.safety.default_timeout_seconds
        )
        out_path = exp_store.correctness_output_path(rec.id)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            f"$ {' '.join(argv)}\nexit={res.exit_code}\n"
            f"--- STDOUT ---\n{res.stdout}\n--- STDERR ---\n{res.stderr}\n",
            encoding="utf-8",
        )
        passed = res.classification == ExecutionClassification.OK and res.exit_code == 0
        corr = CorrectnessResult(
            command=argv,
            passed=passed,
            exit_code=res.exit_code if res.exit_code is not None else 1,
            output_ref=str(out_path.relative_to(state.project_root)),
        )
        updated = attach_correctness(rec, corr)
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    exp_store.save(updated, event="experiment_correctness_checked")
    _emit_exp("check", updated, json_out=json_out)
    if not corr.passed:
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE))


@optimise_app.command("candidate")
def candidate_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    iterations: Annotated[
        int | None, typer.Option("--iterations", help="Measurement iterations.")
    ] = None,
    warmup: Annotated[int | None, typer.Option("--warmup", help="Warmup iterations.")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without running.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Run candidate benchmark via P4 BenchmarkExecutor and attach to experiment."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        defn = _load_definition_by_name(
            state.project_root, cfg.storage.directory, rec.benchmark_name
        )
        if defn is None:
            raise StorageError(f"Benchmark definition '{rec.benchmark_name}' not found.")
        if dry_run:
            # Still validate gate 2 on dry run
            transition_experiment(
                rec,
                ExperimentState.CANDIDATE_BENCHMARKED,
                reason="Dry-run candidate gate check.",
                require_correctness_tests=cfg.optimisation.require_correctness_tests,
            )
            _emit_exp("candidate", rec, json_out=json_out, extra={"dry_run": True})
            return

        # Enforce gate 2 before running the benchmark
        transition_experiment(
            rec,
            ExperimentState.CANDIDATE_BENCHMARKED,
            reason="Pre-check before candidate run.",
            require_correctness_tests=cfg.optimisation.require_correctness_tests,
        )
        executor = BenchmarkExecutor(state.project_root, cfg)
        run = executor.run_definition(
            defn,
            project_id=resolve_project_id(state.project_root, cfg),
            cli_warmup=warmup,
            cli_iterations=iterations,
        )
        updated = rec.model_copy(update={"candidate_benchmark_id": run.id})
        updated = transition_experiment(
            updated,
            ExperimentState.CANDIDATE_BENCHMARKED,
            reason=f"Candidate run {run.id} finished ({run.status.value}).",
            require_correctness_tests=cfg.optimisation.require_correctness_tests,
            candidate_run=run,
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    exp_store.save(updated, event="experiment_candidate_benchmarked")
    _emit_exp("candidate", updated, json_out=json_out)


@optimise_app.command("compare")
def compare_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    metric: Annotated[str, typer.Option("--metric", help="Metric to evaluate.")] = "duration_ms",
    budget: Annotated[Path | None, typer.Option("--budget", help="Path to budgets YAML.")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Run P6 regression comparison and copy verdict verbatim onto the experiment."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, bench_store = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        if not rec.baseline_benchmark_id or not rec.candidate_benchmark_id:
            raise GateViolationError(
                "Experiment requires both baseline_benchmark_id and candidate_benchmark_id.",
                safety_related=False,
            )
        base_run = bench_store.get_run(rec.baseline_benchmark_id)
        cand_run = bench_store.get_run(rec.candidate_benchmark_id)

        # Gate 5 check before comparison
        transition_experiment(
            rec,
            ExperimentState.COMPARED,
            reason="Checking fingerprint compatibility.",
            baseline_run=base_run,
            candidate_run=cand_run,
        )

        budgets = (
            load_budgets(budget)
            if budget is not None
            else load_budgets_if_present(state.project_root)
        )
        resolved_budget = resolve_budget(budgets, rec.benchmark_name, metric)
        base_samples = list(bench_store.get_raw(base_run.id, metric).samples)
        cand_samples = list(bench_store.get_raw(cand_run.id, metric).samples)

        env_cmp: EnvironmentComparison | None = None
        ep_a = bench_store.env_path(base_run.environment_id)
        ep_b = bench_store.env_path(cand_run.environment_id)
        if ep_a.is_file() and ep_b.is_file():
            env_cmp = compare_environments(
                EnvironmentRecord.model_validate(bench_store.storage.read_json(ep_a)),
                EnvironmentRecord.model_validate(bench_store.storage.read_json(ep_b)),
            )

        reg_res = evaluate_regression(
            base_run,
            cand_run,
            metric,
            base_samples,
            cand_samples,
            budget=resolved_budget,
            env_comparison=env_cmp,
            compare_environment=cfg.regression.compare_environment,
            require_correctness_tests=cfg.regression.require_correctness_tests,
            confidence_level=cfg.analysis.confidence_level,
            minimum_samples=cfg.analysis.minimum_samples,
        )
        comp_id = generate_id("cmp")
        updated = rec.model_copy(
            update={
                "comparison_id": comp_id,
                "performance_verdict": reg_res.verdict,
            }
        )
        updated = transition_experiment(
            updated,
            ExperimentState.COMPARED,
            reason=f"Compared {cand_run.id} vs {base_run.id}: verdict={reg_res.verdict.value}.",
            baseline_run=base_run,
            candidate_run=cand_run,
        )
    except (
        StorageError,
        FileNotFoundError,
        ValueError,
        GateViolationError,
        IllegalTransitionError,
    ) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_compared")
    _emit_exp(
        "compare",
        updated,
        json_out=json_out,
        extra={"dry_run": dry_run, "regression_result": reg_res.model_dump(mode="json")},
    )


@optimise_app.command("decide")
def decide_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    decision: Annotated[
        ExperimentDecision,
        typer.Option(
            "--decision", help="Decision: keep|revert|revise|inconclusive|rejected|blocked."
        ),
    ],
    reason: Annotated[str, typer.Option("--reason", help="Decision rationale.")],
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Record the final experiment decision and mark it recorded."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, bench_store = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        cand_run = (
            bench_store.get_run(rec.candidate_benchmark_id) if rec.candidate_benchmark_id else None
        )
        validate_decision(
            rec,
            decision,
            candidate_run=cand_run,
            require_correctness_tests=cfg.optimisation.require_correctness_tests,
        )
        updated = rec.model_copy(update={"decision": decision, "decision_reason": reason})
        updated = transition_experiment(
            updated,
            ExperimentState.DECIDED,
            reason=f"Decision '{decision.value}': {reason}",
        )
        updated = transition_experiment(
            updated,
            ExperimentState.RECORDED,
            reason="Experiment decision recorded.",
        )
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_recorded")
    _emit_exp("decide", updated, json_out=json_out, extra={"dry_run": dry_run})


@optimise_app.command("abort")
def abort_cmd(
    ctx: typer.Context,
    experiment_id: Annotated[str, typer.Argument(help="Experiment ID.")],
    reason: Annotated[str, typer.Option("--reason", help="Abort reason.")] = "Aborted by user",
    dry_run: Annotated[bool, typer.Option("--dry-run", help="Preview without saving.")] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Abort an active experiment."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    _, exp_store, _ = _stores(state.project_root, cfg)
    try:
        rec = exp_store.get(experiment_id)
        updated = transition_experiment(rec, ExperimentState.ABORTED, reason=reason)
    except (StorageError, GateViolationError, IllegalTransitionError) as exc:
        if isinstance(exc, (GateViolationError, IllegalTransitionError)):
            raise _handle_gate_error(exc, json_out=json_out) from exc
        raise _fail_exit(str(exc), ExitCode.INVALID_ARGS_OR_CONFIG, json_out=json_out) from exc

    if not dry_run:
        exp_store.save(updated, event="experiment_aborted")
    _emit_exp("abort", updated, json_out=json_out, extra={"dry_run": dry_run})
