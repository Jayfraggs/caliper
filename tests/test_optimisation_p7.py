"""Tests for P7 guided optimisation: state machine, hard gates, risk, Git, history, CLI."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    resolve_sampling_plan,
    summarize_samples,
)
from caliper.cli import app
from caliper.config import CaliperConfig, ConfigError, load_config
from caliper.experiments import (
    ALLOWED_TRANSITIONS,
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
    capture_git_change_state,
    capture_git_start_state,
    classify_change_type,
    inspect_diff_escalations,
    transition_experiment,
    validate_decision,
)
from caliper.models import ExitCode
from caliper.regression import Verdict
from caliper.safety import ActionKind, RiskTier, SafetyAction, SafetyBlockedError, SafetyPolicy
from caliper.storage import JsonStorage

runner = CliRunner()


def _make_exp(
    *,
    state: ExperimentState = ExperimentState.IDENTIFIED,
    tier: RiskTier = RiskTier.GREEN,
) -> ExperimentRecord:
    now = datetime.now(UTC)
    return ExperimentRecord(
        id="exp-test00000001",
        project_id="proj-1234567890ab",
        benchmark_name="micro",
        title="Speed up hot loop",
        state=state,
        tier=tier,
        created_at=now,
        updated_at=now,
    )


def _make_run(
    run_id: str, *, fp: str = "a" * 64, status: BenchmarkStatus = BenchmarkStatus.COMPLETED
) -> BenchmarkRun:
    now = datetime.now(UTC)
    samples = [10.0] * 25
    return BenchmarkRun(
        id=run_id,
        project_id="proj-1234567890ab",
        definition_name="micro",
        definition_fingerprint=fp,
        status=status,
        sampling_plan=resolve_sampling_plan(
            BenchmarkDefinition(name="micro", command=["echo", "ok"])
        ),
        environment_id="env-111111111111",
        started_at=now,
        ended_at=now,
        monotonic_duration_seconds=1.0,
        summaries={"duration_ms": summarize_samples("duration_ms", "ms", samples)},
    )


def test_config_1_4_optimisation_constraints(tmp_path: Path) -> None:
    cfg = CaliperConfig()
    assert cfg.schema_version == "1.6"
    assert cfg.optimisation.execution_mode == "guided"
    assert cfg.optimisation.auto_revert_failed_changes is False

    bad = tmp_path / "bad.yaml"
    bad.write_text(
        "schema_version: '1.4'\noptimisation:\n  auto_revert_failed_changes: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(bad)


def test_state_machine_exhaustive_legal_and_illegal_transitions() -> None:
    for src in ExperimentState:
        allowed = ALLOWED_TRANSITIONS[src]
        for dst in ExperimentState:
            exp = _make_exp(state=src, tier=RiskTier.GREEN).model_copy(
                update={
                    "baseline_id": "base-1",
                    "baseline_benchmark_id": "bench-b",
                    "correctness": CorrectnessResult(command=["echo"], passed=True, exit_code=0),
                }
            )
            if dst in allowed:
                updated = transition_experiment(exp, dst, reason="test")
                assert updated.state == dst
                assert updated.transitions[-1].from_state == src
                assert updated.transitions[-1].to_state == dst
            else:
                with pytest.raises(IllegalTransitionError):
                    transition_experiment(exp, dst, reason="illegal")


def test_hard_gates_1_to_5_block_bypasses() -> None:
    # Gate 1: No experiment without baseline
    exp1 = _make_exp(state=ExperimentState.IDENTIFIED)
    with pytest.raises(GateViolationError, match="Hard gate 1"):
        transition_experiment(exp1, ExperimentState.BASELINED, reason="skip baseline")

    # Gate 2: No candidate_benchmarked before correctness_checked passed
    exp2 = _make_exp(state=ExperimentState.APPLIED)
    with pytest.raises(GateViolationError, match="Hard gate 2"):
        transition_experiment(exp2, ExperimentState.CANDIDATE_BENCHMARKED, reason="skip check")

    # Gate 3: keep requires completed candidate, passing correctness, and non-FAIL/INCONCLUSIVE
    exp3 = _make_exp(state=ExperimentState.COMPARED).model_copy(
        update={
            "correctness": CorrectnessResult(command=["echo"], passed=True, exit_code=0),
            "candidate_benchmark_id": "bench-c",
            "comparison_id": "cmp-1",
            "performance_verdict": Verdict.INCONCLUSIVE,
        }
    )
    with pytest.raises(GateViolationError, match="Hard gate 3"):
        validate_decision(exp3, ExperimentDecision.KEEP, candidate_run=_make_run("bench-c"))
    # INCONCLUSIVE allows revise/inconclusive/revert/rejected
    validate_decision(exp3, ExperimentDecision.INCONCLUSIVE, candidate_run=_make_run("bench-c"))

    # Gate 4: AMBER/RED cannot leave proposed -> applied without approval
    exp4 = _make_exp(state=ExperimentState.PROPOSED, tier=RiskTier.AMBER)
    with pytest.raises(GateViolationError, match="Hard gate 4"):
        transition_experiment(exp4, ExperimentState.APPLIED, reason="bypass approval")

    # Gate 5: Definition fingerprint mismatch blocks comparison
    exp5 = _make_exp(state=ExperimentState.CANDIDATE_BENCHMARKED)
    with pytest.raises(GateViolationError, match="Hard gate 5"):
        transition_experiment(
            exp5,
            ExperimentState.COMPARED,
            reason="compare",
            baseline_run=_make_run("bench-b", fp="a" * 64),
            candidate_run=_make_run("bench-c", fp="b" * 64),
        )


def test_crash_resume_persists_across_restarts(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    store1 = ExperimentStore(storage)
    exp = _make_exp().model_copy(
        update={"baseline_id": "base-1", "baseline_benchmark_id": "bench-b"}
    )
    exp = transition_experiment(exp, ExperimentState.BASELINED, reason="baselined")
    store1.save(exp, event="experiment_baselined")

    # Simulate process restart with a fresh ExperimentStore instance
    store2 = ExperimentStore(JsonStorage(tmp_path / ".caliper"))
    loaded = store2.get(exp.id)
    assert loaded.state == ExperimentState.BASELINED
    resumed = transition_experiment(loaded, ExperimentState.HYPOTHESISED, reason="resumed")
    store2.save(resumed)
    assert store2.get(exp.id).state == ExperimentState.HYPOTHESISED


def test_risk_classification_diff_escalation_and_safety_approvals(tmp_path: Path) -> None:
    assert classify_change_type(ChangeType.LOCAL_ALGORITHM) == RiskTier.GREEN
    assert classify_change_type(ChangeType.CACHING) == RiskTier.AMBER
    assert classify_change_type(ChangeType.SECURITY_RELEVANT) == RiskTier.RED
    assert classify_change_type("unknown-kind") == RiskTier.RED

    tier, flags, warnings = inspect_diff_escalations(
        ["pyproject.toml", "src/auth/login.py", "tests/test_a.py"],
        "-    assert result == 42\n+    @pytest.mark.skip\n",
        declared_scope=["src/core/"],
    )
    assert tier == RiskTier.RED
    assert any(f.startswith("dependency_manifest_touched:") for f in flags)
    assert any(f.startswith("sensitive_file_touched:") for f in flags)
    assert "test_or_assertion_weakened" in flags
    assert any(w.startswith("outside_declared_scope:") for w in warnings)

    # Approval flows: non-interactive denied, interactive simulated approved
    cfg = CaliperConfig()
    storage = JsonStorage(tmp_path / ".caliper")
    policy = SafetyPolicy(
        cfg.safety, storage=storage, history_path=storage.root / "history" / "events.jsonl"
    )
    action = SafetyAction(
        kind=ActionKind.MODIFY_DEPENDENCY, target="experiment:exp-1", reversible=True
    )
    with pytest.raises(SafetyBlockedError):
        policy.enforce(action, interactive=False, actor="ci")
    decision = policy.enforce(action, interactive=True, prompt_fn=lambda _: True, actor="alice")
    assert decision.outcome.value == "allow"

    exp = _make_exp(state=ExperimentState.AWAITING_APPROVAL, tier=RiskTier.AMBER)
    approved = attach_approval(
        exp,
        ApprovalRecord(
            who="alice",
            when=datetime.now(UTC),
            scope=action.scope,
            tier=RiskTier.AMBER,
            approved=True,
        ),
    )
    assert approved.state == ExperimentState.APPROVED


def test_git_absent_dirty_and_clean_behavior(tmp_path: Path) -> None:
    # 1. Without Git: revert_safety == "unknown", requires recovery_plan
    target = tmp_path / "work.py"
    target.write_text("x = 1\n", encoding="utf-8")
    no_git_start = capture_git_start_state(tmp_path, git_executable="")
    assert no_git_start.git_available is False
    assert no_git_start.revert_safety == "unknown"

    git_after, _ = capture_git_change_state(
        tmp_path, no_git_start, changed_files=["work.py"], git_executable=""
    )
    assert "work.py" in git_after.file_hashes
    exp = _make_exp(state=ExperimentState.PROPOSED).model_copy(update={"git": git_after})
    with pytest.raises(GateViolationError, match="recovery_plan"):
        transition_experiment(exp, ExperimentState.APPLIED, reason="no recovery plan")

    exp_with_plan = exp.model_copy(update={"recovery_plan": "Restore work.py from backup."})
    assert (
        transition_experiment(exp_with_plan, ExperimentState.APPLIED, reason="ok").state
        == ExperimentState.APPLIED
    )

    # 2. With Git: clean -> dirty -> revert_command_text (never mutates Git)
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "app.py"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)

    clean_start = capture_git_start_state(repo)
    assert clean_start.git_available is True
    assert clean_start.dirty_at_start is False

    (repo / "app.py").write_text("x = 2\n", encoding="utf-8")
    dirty_start = capture_git_start_state(repo)
    assert dirty_start.dirty_at_start is True

    changed_state, diff_text = capture_git_change_state(repo, clean_start)
    assert "app.py" in changed_state.changed_files
    assert "git restore --source=" in (changed_state.revert_command_text or "")
    assert "+x = 2" in diff_text


def test_history_awareness_surfaces_prior_failures(tmp_path: Path) -> None:
    store = ExperimentStore(JsonStorage(tmp_path / ".caliper"))
    failed = _make_exp(state=ExperimentState.RECORDED).model_copy(
        update={
            "id": "exp-oldfail00001",
            "title": "Cache matrix lookup",
            "changed_files": ["src/calc.py"],
            "decision": ExperimentDecision.REVERT,
            "decision_reason": "Regressed memory",
        }
    )
    store.save(failed)
    hits = store.find_prior_failures(
        benchmark_name="micro", title="Cache matrix", files=["src/calc.py"]
    )
    assert len(hits) == 1
    assert hits[0].experiment_id == "exp-oldfail00001"
    assert HISTORICAL_DISCLAIMER == "historical records are evidence, not universal truths"


def test_full_acceptance_workflow_with_real_p4_p6_p7(tmp_path: Path) -> None:
    """Acceptance workflow: init -> inspect -> benchmark -> regress -> optimise -> keep."""
    import sys

    work_py = tmp_path / "work.py"
    # Slow baseline version (~40ms) so optimising it yields a true >50% speedup
    work_py.write_text(
        "import sys, time\n"
        "mode = sys.argv[1] if len(sys.argv) > 1 else 'run'\n"
        "if mode != 'check':\n"
        "    time.sleep(0.04)\n"
        "assert sum(range(10)) == 45\n",
        encoding="utf-8",
    )

    assert runner.invoke(app, ["--project", str(tmp_path), "init", "--json"]).exit_code == 0
    assert runner.invoke(app, ["--project", str(tmp_path), "inspect", "--json"]).exit_code == 0

    caliper_dir = tmp_path / ".caliper"
    (caliper_dir / "budgets.yaml").write_text(
        "version: '1.0'\nperformance_budgets:\n"
        "  - benchmark: micro\n"
        "    metric: duration_ms\n"
        "    warning_pct: 5.0\n"
        "    failure_pct: 10.0\n"
        "    min_samples: 20\n",
        encoding="utf-8",
    )
    defn = {
        "schema_version": "1.0",
        "name": "micro",
        "category": "microbenchmark",
        "adapter": "generic",
        "command": [sys.executable, "work.py"],
        "correctness_command": [sys.executable, "work.py", "check"],
        "warmup_iterations": 1,
        "measurement_iterations": 22,
        "minimum_samples": 20,
    }
    defs_dir = caliper_dir / "benchmarks" / "definitions"
    defs_dir.mkdir(parents=True, exist_ok=True)
    (defs_dir / "micro.yaml").write_text(yaml.safe_dump(defn), encoding="utf-8")

    # 1. Baseline run
    b_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "benchmark", "--name", "micro", "--save-baseline", "--json"],
    )
    assert b_res.exit_code == 0

    # 2. Inject regression (~140ms sleep) and detect via `caliper regression --run`
    work_py.write_text(
        "import time\ntime.sleep(0.14)\nassert sum(range(10)) == 45\n",
        encoding="utf-8",
    )
    reg_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "regression", "--run", "--policy", "fail", "--json"],
    )
    assert reg_res.exit_code == int(ExitCode.REGRESSION_DETECTED), reg_res.stdout
    assert json.loads(reg_res.stdout)["results"][0]["verdict"] == "FAIL"

    # 3. Guided optimisation lifecycle
    start_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "optimise",
            "start",
            "--benchmark",
            "micro",
            "--title",
            "Remove sleep regression",
            "--file",
            "work.py",
            "--json",
        ],
    )
    assert start_res.exit_code == 0
    exp_id = json.loads(start_res.stdout)["experiment"]["id"]

    assert (
        runner.invoke(
            app, ["--project", str(tmp_path), "optimise", "baseline", exp_id, "--json"]
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "--project",
                str(tmp_path),
                "optimise",
                "hypothesis",
                exp_id,
                "--hypothesis",
                "Removing unnecessary sleep reduces duration_ms below baseline",
                "--change-type",
                "local-algorithm",
                "--json",
            ],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app,
            [
                "--project",
                str(tmp_path),
                "optimise",
                "propose",
                exp_id,
                "--recovery-plan",
                "Restore work.py",
                "--json",
            ],
        ).exit_code
        == 0
    )

    # Apply the fix
    work_py.write_text("assert sum(range(10)) == 45\n", encoding="utf-8")
    assert (
        runner.invoke(
            app,
            [
                "--project",
                str(tmp_path),
                "optimise",
                "record-change",
                exp_id,
                "--file",
                "work.py",
                "--recovery-plan",
                "Restore work.py",
                "--json",
            ],
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app, ["--project", str(tmp_path), "optimise", "check", exp_id, "--json"]
        ).exit_code
        == 0
    )
    assert (
        runner.invoke(
            app, ["--project", str(tmp_path), "optimise", "candidate", exp_id, "--json"]
        ).exit_code
        == 0
    )
    cmp_res = runner.invoke(
        app, ["--project", str(tmp_path), "optimise", "compare", exp_id, "--json"]
    )
    assert cmp_res.exit_code == 0
    assert json.loads(cmp_res.stdout)["experiment"]["performance_verdict"] == "PASS"

    dec_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "optimise",
            "decide",
            exp_id,
            "--decision",
            "keep",
            "--reason",
            "Correctness passed and regression resolved",
            "--json",
        ],
    )
    assert dec_res.exit_code == 0
    final_exp = json.loads(dec_res.stdout)["experiment"]
    assert final_exp["state"] == "recorded"
    assert final_exp["decision"] == "keep"
    assert (caliper_dir / "history" / "events.jsonl").is_file()
