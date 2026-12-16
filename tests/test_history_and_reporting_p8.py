"""Tests for P8 history queries, trends, reporting, retention, SQLite index, and validate."""

from __future__ import annotations

import json
import os
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    BenchmarkStore,
    RawMetricSamples,
    resolve_sampling_plan,
    summarize_samples,
)
from caliper.cli import app
from caliper.config import CaliperConfig, StorageRetentionConfig
from caliper.environment import capture_environment_record
from caliper.experiments import (
    ExperimentDecision,
    ExperimentRecord,
    ExperimentState,
    ExperimentStore,
)
from caliper.history import (
    HISTORICAL_EVIDENCE_LABEL,
    check_index_drift,
    execute_prune,
    index_db_path,
    plan_prune,
    query_env_diff,
    query_events,
    query_runs,
    query_runs_indexed,
    query_trends,
    rebuild_index,
)
from caliper.models import ExitCode
from caliper.profiling.models import ParseStatus, ProfileMode, ProfileRecord, ProfileStatus
from caliper.reporting import ReportKind, generate_report
from caliper.storage import JsonStorage

runner = CliRunner()


def _seed_store(tmp_path: Path) -> tuple[JsonStorage, str, str, str]:
    caliper_dir = tmp_path / ".caliper"
    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()
    bstore = BenchmarkStore(storage)
    estore = ExperimentStore(storage)

    env1 = capture_environment_record(tmp_path)
    env2 = env1.model_copy(update={"id": "env-222222222222", "cpu_model": "Other-CPU"})
    now = datetime.now(UTC)

    def mk_run(rid: str, vals: list[float], env: object, offset_m: int) -> BenchmarkRun:
        ts = now - timedelta(minutes=offset_m)
        run = BenchmarkRun(
            id=rid,
            project_id="proj-1234567890ab",
            definition_name="micro",
            definition_fingerprint="a" * 64,
            status=BenchmarkStatus.COMPLETED,
            sampling_plan=resolve_sampling_plan(
                BenchmarkDefinition(name="micro", command=["echo", "ok"])
            ),
            environment_id=env.id,  # type: ignore[attr-defined]
            started_at=ts,
            ended_at=ts,
            monotonic_duration_seconds=1.0,
            metric_refs={"duration_ms": f"benchmarks/raw/{rid}/duration_ms.json"},
            summaries={"duration_ms": summarize_samples("duration_ms", "ms", vals)},
            correctness_status="passed",
        )
        raw = RawMetricSamples(benchmark_id=rid, metric="duration_ms", unit="ms", samples=vals)
        bstore.save_run(run, {"duration_ms": raw}, env=env)  # type: ignore[arg-type]
        return run

    r1 = mk_run("run-000000000001", [100.0] * 25, env1, 30)
    r2 = mk_run("run-000000000002", [90.0] * 25, env2, 10)
    base1 = bstore.save_baseline(r1)
    bstore.save_baseline(r2, replace=True)

    exp = ExperimentRecord(
        id="exp-000000000001",
        project_id="proj-1234567890ab",
        benchmark_name="micro",
        title="Test optimisation",
        state=ExperimentState.RECORDED,
        baseline_id=base1.id,
        baseline_benchmark_id=r1.id,
        candidate_benchmark_id=r2.id,
        decision=ExperimentDecision.KEEP,
        created_at=now,
        updated_at=now,
    )
    estore.save(exp, event="experiment_recorded")

    prof = ProfileRecord(
        id="prof-000000000001",
        project_id="proj-1234567890ab",
        tool="cprofile",
        mode=ProfileMode.CPU,
        target="work.py",
        environment_id=env1.id,
        started_at=now,
        ended_at=now,
        duration_seconds=0.5,
        status=ProfileStatus.COMPLETED,
        overhead_disclosure="cProfile overhead",
        parse_status=ParseStatus.PARSED,
    )
    (caliper_dir / "profiles").mkdir(parents=True, exist_ok=True)
    storage.write_json_atomic(
        caliper_dir / "profiles" / f"{prof.id}.json", prof.model_dump(mode="json")
    )
    return storage, r1.id, r2.id, exp.id


def test_history_queries_trends_env_diff_and_large_store(tmp_path: Path) -> None:
    storage, r1_id, r2_id, _ = _seed_store(tmp_path)

    trend = query_trends(storage, "micro", "duration_ms")
    assert trend["disclaimer"] == HISTORICAL_EVIDENCE_LABEL
    assert len(trend["points"]) == 2
    assert trend["points"][1]["env_changed"] is True
    assert len(trend["sparkline"]) == 2

    diff = query_env_diff(storage, r1_id, r2_id)
    assert diff["comparability"]["status"] == "different"

    # CLI checks
    res = runner.invoke(
        app, ["--project", str(tmp_path), "history", "trends", "--benchmark", "micro", "--json"]
    )
    assert res.exit_code == 0
    assert json.loads(res.stdout)["disclaimer"] == HISTORICAL_EVIDENCE_LABEL

    # Large-store test: 2,500 events
    events_path = storage.root / "history" / "events.jsonl"
    with events_path.open("a", encoding="utf-8") as handle:
        for i in range(2500):
            handle.write(json.dumps({"event": "tick", "seq": i}) + "\n")
    t0 = time.perf_counter()
    events = query_events(storage, limit=100)
    elapsed = time.perf_counter() - t0
    assert len(events) == 100
    assert elapsed < 1.0


def test_reports_all_kinds_links_resolve_and_deterministic(tmp_path: Path) -> None:
    storage, r1_id, r2_id, exp_id = _seed_store(tmp_path)

    for kind, tid, bid in [
        (ReportKind.RUN, r1_id, None),
        (ReportKind.COMPARISON, r2_id, r1_id),
        (ReportKind.EXPERIMENT, exp_id, None),
        (ReportKind.PROFILE, "prof-000000000001", None),
        (ReportKind.SUMMARY, None, None),
    ]:
        out1 = generate_report(
            storage,
            tmp_path,
            kind,
            target_id=tid,
            baseline_id=bid,
            generated_at="2026-12-16T00:00:00Z",
        )
        out2 = generate_report(
            storage,
            tmp_path,
            kind,
            target_id=tid,
            baseline_id=bid,
            generated_at="2026-12-16T00:00:00Z",
        )
        assert out1["report"] == out2["report"]
        assert out1["report"]["evidence_links"]
        for link in out1["report"]["evidence_links"]:
            assert (storage.root / link).exists(), f"Broken link: {link}"

    idx = storage.read_json(storage.root / "reports" / "index.json")
    assert len(idx["reports"]) == 5


def test_retention_prune_dry_run_protected_and_safety_policy(tmp_path: Path) -> None:
    storage, r1_id, _, _ = _seed_store(tmp_path)
    cfg = CaliperConfig()

    # Protected categories can never be selected
    for protected in ("baselines", "experiments", "history"):
        with pytest.raises(ValueError, match="cannot be pruned"):
            plan_prune(storage, cfg.storage.retention, categories=[protected])

    # Create an old unreferenced raw dir + old cache file
    unref_raw = storage.root / "benchmarks" / "raw" / "run-unref0000001"
    unref_raw.mkdir(parents=True, exist_ok=True)
    (unref_raw / "duration_ms.json").write_text("{}", encoding="utf-8")
    old_ts = time.time() - (120 * 86400)
    os.utime(unref_raw, (old_ts, old_ts))

    # Referenced r1 raw dir even if old must NEVER be selected
    os.utime(storage.root / "benchmarks" / "raw" / r1_id, (old_ts, old_ts))

    retention = StorageRetentionConfig(raw_data_days=90)
    candidates = plan_prune(storage, retention, categories=["raw_data"])
    paths = [c.path for c in candidates]
    assert unref_raw in paths
    assert (storage.root / "benchmarks" / "raw" / r1_id) not in paths

    # Dry-run does not delete
    dry = execute_prune(storage, candidates, cfg.safety, dry_run=True)
    assert dry["deleted"] is False
    assert unref_raw.exists()

    # Non-interactive apply without token is denied (exit 7)
    res = runner.invoke(
        app, ["--project", str(tmp_path), "history", "prune", "--category", "raw_data", "--apply"]
    )
    assert res.exit_code == int(ExitCode.SAFETY_BLOCKED)
    assert unref_raw.exists()

    # Scoped token allows deletion
    applied = execute_prune(
        storage,
        candidates,
        cfg.safety,
        dry_run=False,
        approval_token=f"delete_data:prune:{len(candidates)}_items",
    )
    assert applied["deleted"] is True
    assert not unref_raw.exists()


def test_sqlite_index_parity_corruption_and_validate_completeness(tmp_path: Path) -> None:
    storage, _, _, _ = _seed_store(tmp_path)
    runner.invoke(app, ["--project", str(tmp_path), "init"])

    # Works with SQLite disabled
    canon = [r.model_dump(mode="json") for r in query_runs(storage)]
    assert len(canon) == 2

    # Reindex & verify parity
    counts = rebuild_index(storage)
    assert counts["runs"] == 2
    indexed = query_runs_indexed(storage)
    assert indexed == canon
    assert check_index_drift(storage) == []

    # Corrupt SQLite file -> queries still work from canonical JSON, validate detects corruption
    db_path = index_db_path(storage)
    db_path.write_bytes(b"corrupt-sqlite-bytes")
    assert query_runs_indexed(storage) == canon
    assert check_index_drift(storage)

    val_res = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert val_res.exit_code != 0
    assert any("SQLite index" in err for err in json.loads(val_res.stdout)["data_errors"])

    # Reindex restores clean state -> validate passes
    assert runner.invoke(app, ["--project", str(tmp_path), "history", "reindex"]).exit_code == 0
    assert runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"]).exit_code == 0

    # Orphaned raw dir detected by validate
    orphan = storage.root / "benchmarks" / "raw" / "run-orphan000001"
    orphan.mkdir(parents=True, exist_ok=True)
    val_orphan = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert val_orphan.exit_code != 0
    assert any(
        "Orphaned raw benchmark directory" in e
        for e in json.loads(val_orphan.stdout)["data_errors"]
    )
