"""Tests for P6 regression engine, budgets, 8-factor analysis ranking, and CLI."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from typer.testing import CliRunner

from caliper.analysis import FACTOR_WEIGHTS, build_analysis_finding, rank_bottlenecks
from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    BenchmarkStore,
    MetricDirection,
    RawMetricSamples,
    ReliabilityFlag,
    resolve_sampling_plan,
    summarize_samples,
)
from caliper.cli import app
from caliper.environment import EnvironmentComparison
from caliper.models import ExitCode
from caliper.profiling.models import (
    AllocationHotspot,
    ParseStatus,
    ProfileMode,
    ProfileRecord,
    ProfileStatus,
    TopFunction,
)
from caliper.regression import (
    BudgetsFile,
    PerformanceBudget,
    RegressionPolicy,
    Verdict,
    evaluate_regression,
    load_budgets,
    policy_exit_code,
    resolve_budget,
)
from caliper.storage import JsonStorage

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def _make_run(
    run_id: str,
    samples: list[float],
    *,
    name: str = "micro",
    metric: str = "duration_ms",
    unit: str = "ms",
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    status: BenchmarkStatus = BenchmarkStatus.COMPLETED,
    env_id: str = "env-111111111111",
    correctness_status: str | None = "passed",
    flags: list[ReliabilityFlag] | None = None,
) -> tuple[BenchmarkRun, RawMetricSamples]:
    summary = summarize_samples(metric, unit, samples, direction=direction)
    now = datetime.now(UTC)
    run = BenchmarkRun(
        id=run_id,
        project_id="proj-1234567890ab",
        definition_name=name,
        definition_fingerprint="a" * 64,
        status=status,
        sampling_plan=resolve_sampling_plan(BenchmarkDefinition(name=name, command=["echo", "ok"])),
        environment_id=env_id,
        started_at=now,
        ended_at=now,
        monotonic_duration_seconds=1.0,
        metric_refs={metric: f"benchmarks/raw/{run_id}/{metric}.json"},
        summaries={metric: summary},
        reliability_flags=flags or [],
        correctness_status=correctness_status,
    )
    raw = RawMetricSamples(
        benchmark_id=run_id,
        metric=metric,
        unit=unit,
        samples=samples,
    )
    return run, raw


def test_budgets_template_and_wildcard_resolution(tmp_path: Path) -> None:
    budgets = load_budgets(REPO_ROOT / "templates" / "performance-budget.yaml")
    assert len(budgets.performance_budgets) >= 1
    exact = resolve_budget(budgets, "example-microbenchmark", "duration_ms")
    assert exact is not None
    assert exact.failure_pct == 10.0

    # Wildcard precedence: exact > (bench, *) > (*, metric) > (*, *)
    bf = BudgetsFile(
        performance_budgets=[
            PerformanceBudget(benchmark="*", metric="*", warning_pct=5.0, failure_pct=20.0),
            PerformanceBudget(
                benchmark="*", metric="duration_ms", warning_pct=4.0, failure_pct=15.0
            ),
            PerformanceBudget(benchmark="foo", metric="*", warning_pct=3.0, failure_pct=12.0),
            PerformanceBudget(
                benchmark="foo", metric="duration_ms", warning_pct=2.0, failure_pct=8.0
            ),
        ]
    )
    assert resolve_budget(bf, "foo", "duration_ms").failure_pct == 8.0  # type: ignore[union-attr]
    assert resolve_budget(bf, "foo", "rss_mb").failure_pct == 12.0  # type: ignore[union-attr]
    assert resolve_budget(bf, "bar", "duration_ms").failure_pct == 15.0  # type: ignore[union-attr]
    assert resolve_budget(bf, "bar", "rss_mb").failure_pct == 20.0  # type: ignore[union-attr]

    bad_yaml = tmp_path / "bad.yaml"
    bad_yaml.write_text(
        "performance_budgets:\n"
        "  - benchmark: a\n"
        "    metric: b\n"
        "    warning_pct: 15\n"
        "    failure_pct: 5\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="warning_pct"):
        load_budgets(bad_yaml)


def test_five_verdict_decision_table() -> None:
    base_samples = [100.0 + (i % 3) * 0.2 for i in range(25)]
    fast_samples = [95.0 + (i % 3) * 0.2 for i in range(25)]
    warn_samples = [106.0 + (i % 3) * 0.2 for i in range(25)]
    fail_samples = [120.0 + (i % 3) * 0.2 for i in range(25)]

    b_run, _ = _make_run("bench-base", base_samples)
    p_run, _ = _make_run("bench-pass", fast_samples)
    w_run, _ = _make_run("bench-warn", warn_samples)
    f_run, _ = _make_run("bench-fail", fail_samples)

    budget = PerformanceBudget(
        benchmark="micro", metric="duration_ms", warning_pct=5.0, failure_pct=10.0
    )
    same_env = EnvironmentComparison(status="identical")
    diff_env = EnvironmentComparison(status="different")

    assert (
        evaluate_regression(
            b_run,
            p_run,
            "duration_ms",
            base_samples,
            fast_samples,
            budget=budget,
            env_comparison=same_env,
        ).verdict
        == Verdict.PASS
    )

    assert (
        evaluate_regression(
            b_run,
            w_run,
            "duration_ms",
            base_samples,
            warn_samples,
            budget=budget,
            env_comparison=same_env,
        ).verdict
        == Verdict.WARNING
    )

    assert (
        evaluate_regression(
            b_run,
            f_run,
            "duration_ms",
            base_samples,
            fail_samples,
            budget=budget,
            env_comparison=same_env,
        ).verdict
        == Verdict.FAIL
    )

    # D-19: Never FAIL without a budget; cap at WARNING when CI excludes zero (worsening)
    no_budget_warn = evaluate_regression(
        b_run,
        f_run,
        "duration_ms",
        base_samples,
        fail_samples,
        budget=None,
        env_comparison=same_env,
    )
    assert no_budget_warn.verdict == Verdict.WARNING
    assert "D-19" in no_budget_warn.reasons[0]

    # D-19 deadband: tight +0.5% worsening with no budget -> PASS; exact +1.0% -> WARNING
    tight_base = [100.0] * 25
    tight_half = [100.5] * 25
    tight_one = [101.0] * 25
    tb_run, _ = _make_run("bench-tb", tight_base)
    th_run, _ = _make_run("bench-th", tight_half)
    to_run, _ = _make_run("bench-to", tight_one)
    nb_deadband = evaluate_regression(
        tb_run, th_run, "duration_ms", tight_base, tight_half, budget=None, env_comparison=same_env
    )
    assert nb_deadband.verdict == Verdict.PASS
    assert "deadband" in nb_deadband.reasons[0]
    nb_edge = evaluate_regression(
        tb_run, to_run, "duration_ms", tight_base, tight_one, budget=None, env_comparison=same_env
    )
    assert nb_edge.verdict == Verdict.WARNING
    assert "D-19" in nb_edge.reasons[0]

    # D-19: No budget + clear improvement -> PASS
    no_budget_pass = evaluate_regression(
        b_run,
        p_run,
        "duration_ms",
        base_samples,
        fast_samples,
        budget=None,
        env_comparison=same_env,
    )
    assert no_budget_pass.verdict == Verdict.PASS

    # FX1 T3: No budget + CI straddling zero -> PASS (no statistically supported change)
    noisy_a = [100.0 + (i % 5 - 2) * 5.0 for i in range(25)]
    noisy_b = [100.5 + (i % 5 - 2) * 5.0 for i in range(25)]
    na_run, _ = _make_run("bench-na", noisy_a)
    nb_run, _ = _make_run("bench-nb", noisy_b)
    no_budget_straddle = evaluate_regression(
        na_run,
        nb_run,
        "duration_ms",
        noisy_a,
        noisy_b,
        budget=None,
        env_comparison=same_env,
    )
    assert no_budget_straddle.verdict == Verdict.PASS
    assert "no statistically supported change" in no_budget_straddle.reasons[0]

    # Never FAIL when environment is different or unknown
    diff_env_res = evaluate_regression(
        b_run,
        f_run,
        "duration_ms",
        base_samples,
        fail_samples,
        budget=budget,
        env_comparison=diff_env,
    )
    assert diff_env_res.verdict == Verdict.INCONCLUSIVE

    # BLOCKED on correctness failure or benchmark mismatch
    bad_corr, _ = _make_run("bench-badc", fail_samples, correctness_status="failed")
    assert (
        evaluate_regression(
            b_run,
            bad_corr,
            "duration_ms",
            base_samples,
            fail_samples,
            budget=budget,
            env_comparison=same_env,
        ).verdict
        == Verdict.BLOCKED
    )

    other_bench, _ = _make_run("bench-other", fail_samples, name="other")
    assert (
        evaluate_regression(
            b_run,
            other_bench,
            "duration_ms",
            base_samples,
            fail_samples,
            budget=budget,
            env_comparison=same_env,
        ).verdict
        == Verdict.BLOCKED
    )


def test_policy_exit_code_matrix() -> None:
    expected = {
        (Verdict.PASS, RegressionPolicy.WARNING): ExitCode.SUCCESS,
        (Verdict.WARNING, RegressionPolicy.WARNING): ExitCode.SUCCESS,
        (Verdict.INCONCLUSIVE, RegressionPolicy.WARNING): ExitCode.SUCCESS,
        (Verdict.FAIL, RegressionPolicy.WARNING): ExitCode.SUCCESS,
        (Verdict.BLOCKED, RegressionPolicy.WARNING): ExitCode.SAFETY_BLOCKED,
        (Verdict.PASS, RegressionPolicy.FAIL): ExitCode.SUCCESS,
        (Verdict.WARNING, RegressionPolicy.FAIL): ExitCode.SUCCESS,
        (Verdict.INCONCLUSIVE, RegressionPolicy.FAIL): ExitCode.SUCCESS,
        (Verdict.FAIL, RegressionPolicy.FAIL): ExitCode.REGRESSION_DETECTED,
        (Verdict.BLOCKED, RegressionPolicy.FAIL): ExitCode.SAFETY_BLOCKED,
        (Verdict.PASS, RegressionPolicy.STRICT): ExitCode.SUCCESS,
        (Verdict.WARNING, RegressionPolicy.STRICT): ExitCode.SUCCESS,
        (Verdict.INCONCLUSIVE, RegressionPolicy.STRICT): ExitCode.INCONCLUSIVE,
        (Verdict.FAIL, RegressionPolicy.STRICT): ExitCode.REGRESSION_DETECTED,
        (Verdict.BLOCKED, RegressionPolicy.STRICT): ExitCode.SAFETY_BLOCKED,
    }
    for (verdict, policy), code in expected.items():
        assert policy_exit_code(verdict, policy) == code


def test_eight_factor_ranking_and_finding_separation() -> None:
    assert abs(sum(FACTOR_WEIGHTS.values()) - 1.0) < 1e-9
    assert len(FACTOR_WEIGHTS) == 8

    now = datetime.now(UTC)
    profile = ProfileRecord(
        id="prof-1234567890ab",
        project_id="proj-1234567890ab",
        tool="cprofile",
        mode=ProfileMode.CPU,
        target="app.py",
        environment_id="env-111111111111",
        started_at=now,
        ended_at=now,
        duration_seconds=2.0,
        status=ProfileStatus.COMPLETED,
        overhead_disclosure="cProfile adds overhead.",
        parse_status=ParseStatus.PARSED,
        top_functions=[
            TopFunction(
                name="hot_loop",
                self_time_seconds=1.2,
                cumulative_time_seconds=1.5,
                call_count=5000,
                location="app.py:10",
            ),
            TopFunction(
                name="helper",
                self_time_seconds=0.1,
                cumulative_time_seconds=0.2,
                call_count=100,
                location="app.py:40",
            ),
        ],
        allocation_hotspots=[
            AllocationHotspot(location="app.py:10", size_bytes=1024 * 1024, count=500)
        ],
        io_waits=[{"location": "app.py:10", "seconds": 0.2}],
    )
    run, _ = _make_run("bench-rank", [100.0 + i for i in range(25)])
    finding = build_analysis_finding(profile, run)

    assert len(finding.ranked_bottlenecks) == 2
    assert finding.ranked_bottlenecks[0].name == "hot_loop"
    assert len(finding.ranked_bottlenecks[0].factors) == 8
    assert finding.profile_id == profile.id
    assert finding.observed_facts
    assert finding.inferences
    assert finding.hypotheses
    assert finding.recommendations
    assert all("Hypothesis" in h or "candidate" in h for h in finding.hypotheses)
    # Deterministic on repeat
    assert rank_bottlenecks(profile, run) == finding.ranked_bottlenecks


def test_cli_compare_and_regression_never_runs_by_default(tmp_path: Path) -> None:
    caliper_dir = tmp_path / ".caliper"
    caliper_dir.mkdir()
    (caliper_dir / "budgets.yaml").write_text(
        "version: '1.0'\nperformance_budgets:\n"
        "  - benchmark: micro\n"
        "    metric: duration_ms\n"
        "    warning_pct: 5.0\n"
        "    failure_pct: 10.0\n",
        encoding="utf-8",
    )

    store = BenchmarkStore(JsonStorage(caliper_dir))
    base_samples = [100.0 + (i % 2) * 0.1 for i in range(25)]
    cand_samples = [125.0 + (i % 2) * 0.1 for i in range(25)]
    b_run, b_raw = _make_run("bench-base1", base_samples)
    c_run, c_raw = _make_run("bench-cand1", cand_samples)

    from caliper.environment import capture_environment_record

    env = capture_environment_record(tmp_path)
    b_run = b_run.model_copy(update={"environment_id": env.id})
    c_run = c_run.model_copy(update={"environment_id": env.id})

    store.save_run(b_run, {"duration_ms": b_raw}, env=env)
    store.save_run(c_run, {"duration_ms": c_raw}, env=env)
    base_rec = store.save_baseline(b_run)

    # Compare by baseline ID vs run ID under fail policy -> exit 4
    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "compare",
            "--baseline",
            base_rec.id,
            "--candidate",
            c_run.id,
            "--policy",
            "fail",
            "--json",
        ],
    )
    assert res.exit_code == int(ExitCode.REGRESSION_DETECTED)
    payload = json.loads(res.stdout)
    assert payload["schema"] == "caliper.regression/1"
    assert payload["results"][0]["verdict"] == "FAIL"

    # `caliper regression` without --run evaluates stored runs without running benchmarks
    reg_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "regression", "--policy", "fail", "--json"],
    )
    assert reg_res.exit_code == int(ExitCode.REGRESSION_DETECTED)
    reg_payload = json.loads(reg_res.stdout)
    assert reg_payload["ran_benchmarks"] is False
    assert reg_payload["results"][0]["verdict"] == "FAIL"


def test_regression_persistence_history_and_baseline_labels(tmp_path: Path) -> None:
    from caliper.environment import capture_environment_record
    from caliper.history import check_index_drift, query_events, rebuild_index

    caliper_dir = tmp_path / ".caliper"
    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()
    store = BenchmarkStore(storage)
    env = capture_environment_record(tmp_path)

    base_samples = [100.0 + (i % 2) * 0.1 for i in range(25)]
    cand_samples = [120.0 + (i % 2) * 0.1 for i in range(25)]
    b_run, b_raw = _make_run("bench-lbl-base", base_samples)
    c_run, c_raw = _make_run("bench-lbl-cand", cand_samples)
    b_run = b_run.model_copy(update={"environment_id": env.id})
    c_run = c_run.model_copy(update={"environment_id": env.id})
    store.save_run(b_run, {"duration_ms": b_raw}, env=env)
    store.save_run(c_run, {"duration_ms": c_raw}, env=env)

    # baseline create with --label main
    b_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "baseline", "create", b_run.id, "--label", "main", "--json"],
    )
    assert b_res.exit_code == 0, b_res.stdout + b_res.stderr
    b_data = json.loads(b_res.stdout)["baseline"]
    assert b_data["label"] == "main"

    # baseline list --label main
    l_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "baseline", "list", "--label", "main", "--json"],
    )
    assert l_res.exit_code == 0
    listed = json.loads(l_res.stdout)["baselines"]
    assert len(listed) == 1
    assert listed[0]["id"] == b_data["id"]

    # compare using label 'main' and 'latest' with NO budget -> D-19 WARNING
    cmp_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "compare",
            "--baseline",
            "main",
            "--candidate",
            "latest",
            "--json",
        ],
    )
    assert cmp_res.exit_code == int(ExitCode.SUCCESS)
    cmp_payload = json.loads(cmp_res.stdout)
    res_item = cmp_payload["results"][0]
    assert res_item["verdict"] == "WARNING"
    cmp_id = res_item["comparison_id"]
    assert cmp_id.startswith("cmp-")

    # Persisted under .caliper/regressions/<comparison_id>.json
    reg_file = caliper_dir / "regressions" / f"{cmp_id}.json"
    assert reg_file.is_file()
    reg_disk = json.loads(reg_file.read_text(encoding="utf-8"))
    assert reg_disk["schema_version"] == "1.0"
    assert reg_disk["comparison_id"] == cmp_id

    # Added to history events
    events = query_events(storage, event_type="regression_comparison")
    assert any(e.get("comparison_id") == cmp_id for e in events)

    # Queryable via `caliper history regressions --json`
    h_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "history", "regressions", "--verdict", "WARNING", "--json"],
    )
    assert h_res.exit_code == 0
    h_items = json.loads(h_res.stdout)["regressions"]
    assert any(r["comparison_id"] == cmp_id for r in h_items)

    # SQLite index includes regressions with zero drift
    counts = rebuild_index(storage)
    assert counts["regressions"] == 1
    assert check_index_drift(storage) == []

    # Informational `benchmark compare main latest` resolves labels & latest
    bc_res = runner.invoke(
        app,
        ["--project", str(tmp_path), "benchmark", "compare", "main", "latest", "--json"],
    )
    assert bc_res.exit_code == 0
    bc_data = json.loads(bc_res.stdout)["comparison"]
    assert bc_data["baseline_id"] == b_run.id
    assert bc_data["candidate_id"] == c_run.id


def test_fx1_gaps_closed(tmp_path: Path) -> None:
    from caliper.environment import capture_environment_record
    from caliper.reporting import ReportKind, generate_report

    caliper_dir = tmp_path / ".caliper"
    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()
    (caliper_dir / "config.yaml").write_text("schema_version: '1.7'\n", encoding="utf-8")
    store = BenchmarkStore(storage)
    env = capture_environment_record(tmp_path)

    base_samples = [100.0 + (i % 2) * 0.1 for i in range(25)]
    cand_samples = [120.0 + (i % 2) * 0.1 for i in range(25)]
    b_run, b_raw = _make_run("bench-fx1-base", base_samples, name="demo")
    c_run, c_raw = _make_run("bench-fx1-cand", cand_samples, name="demo")
    b_run = b_run.model_copy(update={"environment_id": env.id})
    c_run = c_run.model_copy(update={"environment_id": env.id})
    store.save_run(b_run, {"duration_ms": b_raw}, env=env)
    store.save_run(c_run, {"duration_ms": c_raw}, env=env)

    # T4: production-reference caveat + baseline show --label
    b_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "baseline",
            "create",
            b_run.id,
            "--label",
            "production-reference",
        ],
    )
    assert b_res.exit_code == 0
    assert "does not verify that the environment is production-like" in b_res.output

    show_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "baseline",
            "show",
            "demo",
            "--label",
            "production-reference",
            "--json",
        ],
    )
    assert show_res.exit_code == 0
    assert json.loads(show_res.stdout)["baseline"]["label"] == "production-reference"

    # T1/T4: compare --no-save persists nothing
    ns_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "compare",
            "--benchmark",
            "demo",
            "--baseline",
            "production-reference",
            "--candidate",
            "latest",
            "--no-save",
            "--json",
        ],
    )
    assert ns_res.exit_code == 0
    assert list((caliper_dir / "regressions").glob("cmp-*.json")) == []

    # T1: saved compare -> history --since, report --kind comparison --id cmp-*, and validate
    sv_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "compare",
            "--benchmark",
            "demo",
            "--baseline",
            "production-reference",
            "--candidate",
            "latest",
            "--json",
        ],
    )
    assert sv_res.exit_code == 0
    cmp_id = json.loads(sv_res.stdout)["results"][0]["comparison_id"]

    since_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "history",
            "regressions",
            "--since",
            "2099-01-01T00:00:00Z",
            "--json",
        ],
    )
    assert since_res.exit_code == 0
    assert json.loads(since_res.stdout)["regressions"] == []

    rep = generate_report(storage, tmp_path, ReportKind.COMPARISON, target_id=cmp_id)
    assert rep["report"]["target_id"] == cmp_id
    assert f"regressions/{cmp_id}.json" in rep["report"]["evidence_links"]

    val_res = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert val_res.exit_code == 0, val_res.stdout
    assert json.loads(val_res.stdout)["ok"] is True
