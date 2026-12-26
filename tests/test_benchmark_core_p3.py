"""Tests for P3 benchmark core: definitions, migration, store, baselines, and validate."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from caliper.benchmarking import (
    BaselineError,
    BaselineExistsError,
    BenchmarkDefinition,
    BenchmarkRun,
    BenchmarkStatus,
    BenchmarkStore,
    RawMetricSamples,
    ReliabilityContext,
    evaluate_reliability,
    load_definition,
    resolve_sampling_plan,
    summarize_samples,
)
from caliper.cli import app
from caliper.comparison import compare_runs
from caliper.config import (
    CURRENT_CONFIG_VERSION,
    DEFAULT_MIGRATIONS,
    CaliperConfig,
    load_config,
)
from caliper.environment import (
    EnvironmentRecord,
    capture_environment_record,
    compare_environments,
)
from caliper.models import ExitCode
from caliper.storage import JsonStorage
from caliper.utils import generate_id

REPO_ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def _make_run(
    run_id: str,
    samples: list[float],
    *,
    status: BenchmarkStatus = BenchmarkStatus.COMPLETED,
    env_id: str = "env-aaaaaaaaaaaa",
    fp: str = "fp-1",
    name: str = "micro",
) -> tuple[BenchmarkRun, dict[str, RawMetricSamples]]:
    summary = summarize_samples("duration_ms", "ms", samples)
    now = datetime.now(UTC)
    run = BenchmarkRun(
        id=run_id,
        project_id="proj-1234567890ab",
        definition_name=name,
        definition_fingerprint=fp,
        status=status,
        sampling_plan=resolve_sampling_plan(BenchmarkDefinition(name=name, command=["echo", "hi"])),
        environment_id=env_id,
        started_at=now,
        ended_at=now,
        monotonic_duration_seconds=1.0,
        metric_refs={"duration_ms": f"benchmarks/raw/{run_id}/duration_ms.json"},
        summaries={"duration_ms": summary},
    )
    raw = {
        "duration_ms": RawMetricSamples(
            benchmark_id=run_id,
            metric="duration_ms",
            unit="ms",
            samples=samples,
        )
    }
    return run, raw


def test_definition_template_and_sampling_plan_precedence() -> None:
    defn = load_definition(REPO_ROOT / "templates" / "benchmark.yaml")
    assert defn.name == "example-microbenchmark"
    assert len(defn.canonical_fingerprint()) == 64

    cfg = CaliperConfig()
    plan_cli = resolve_sampling_plan(
        defn, cfg, cli_warmup=2, cli_iterations=50, cli_minimum_samples=15
    )
    assert plan_cli.warmup_iterations.value == 2
    assert plan_cli.warmup_iterations.source == "cli"
    assert plan_cli.measurement_iterations.source == "cli"

    plan_def = resolve_sampling_plan(defn, cfg)
    assert plan_def.warmup_iterations.source == "definition"

    bare_def = BenchmarkDefinition(name="bare", command=["python3", "-V"])
    plan_cfg = resolve_sampling_plan(bare_def, cfg)
    assert plan_cfg.warmup_iterations.source == "config"

    plan_default = resolve_sampling_plan(bare_def, None)
    assert plan_default.warmup_iterations.source == "default"
    assert plan_default.measurement_iterations.value == 30


def test_real_config_migration_1_0_to_1_1_with_backup(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    backup_dir = tmp_path / "backups"
    v10 = {
        "schema_version": "1.0",
        "project": {"name": "demo", "root": ".", "detection": "automatic"},
        "platform": {"target": "auto"},
        "storage": {"backend": "json", "directory": ".caliper"},
        "safety": {"autonomy": "guarded"},
        "user_note": "keep-me",
    }
    cfg_path.write_text(yaml.safe_dump(v10), encoding="utf-8")

    migrated, applied, bkp = DEFAULT_MIGRATIONS.migrate_file(
        cfg_path, backup_dir, CURRENT_CONFIG_VERSION
    )
    assert applied == [
        "1.0->1.1",
        "1.1->1.2",
        "1.2->1.3",
        "1.3->1.4",
        "1.4->1.5",
        "1.5->1.6",
        "1.6->1.7",
    ]
    assert bkp is not None and bkp.is_file()
    assert migrated["user_note"] == "keep-me"
    assert migrated["storage"]["retain_raw_data"] is True
    assert migrated["safety"]["max_parallel_benchmarks"] == 1
    assert migrated["benchmarking"]["measurement_iterations"] == 30

    # Strip unknown user_note and verify strict loader accepts migrated 1.1 shape
    migrated.pop("user_note")
    cfg_path.write_text(yaml.safe_dump(migrated), encoding="utf-8")
    loaded = load_config(cfg_path)
    assert loaded.schema_version == CURRENT_CONFIG_VERSION


def test_reliability_flags_cover_all_conditions() -> None:
    samples = [10.0 + i * 0.5 for i in range(15)]  # n=15 < 20, monotone drift
    summary = summarize_samples("duration_ms", "ms", samples)
    ctx = ReliabilityContext(
        minimum_samples=20,
        cv_threshold=0.1,
        run_status=BenchmarkStatus.TIMED_OUT,
        warmup_samples=[50.0, 48.0, 46.0],
        load_before=0.5,
        load_after=3.0,
        load_observable=True,
        thermal_power_unstable=True,
        cpu_freq_changed=True,
        tool_versions_before={"pytest": "8.0"},
        tool_versions_after={"pytest": "8.1"},
    )
    flags = evaluate_reliability(samples, summary, ctx)
    codes = {f.code for f in flags}
    assert {
        "incomplete_run",
        "insufficient_repetitions",
        "high_variance",
        "warmup_instability",
        "trend_drift",
        "environment_changed_during_run",
        "tool_version_changed",
        "cpu_contention",
        "thermal_power_instability",
    }.issubset(codes)


def test_environment_record_and_comparability(tmp_path: Path) -> None:
    rec_a = capture_environment_record(tmp_path, extra_env_vars=["PATH"])
    rec_b = rec_a.model_copy(deep=True)
    assert compare_environments(rec_a, rec_b).status == "identical"

    rec_soft = rec_a.model_copy(update={"git_dirty": not bool(rec_a.git_dirty)})
    assert compare_environments(rec_a, rec_soft).status == "compatible"

    for hard_field, new_val in (
        ("os_name", "linux" if rec_a.os_name != "linux" else "windows"),
        ("architecture", "x86_64" if rec_a.architecture != "x86_64" else "arm64"),
        ("cpu_model", "Different CPU"),
        ("logical_cores", 999),
        ("physical_cores", 999),
        ("total_ram_bytes", 123456),
        ("runtimes", {"node": "v99.0.0"}),
        ("tool_versions", {"pyperf": "9.9.9"}),
    ):
        rec_hard = rec_a.model_copy(update={hard_field: new_val})
        comp = compare_environments(rec_a, rec_hard)
        assert comp.status == "different"
        assert any(d.field == hard_field for d in comp.hard_differences)

    empty_env = EnvironmentRecord(id="env-0", os_name="linux")
    assert compare_environments(empty_env, empty_env.model_copy()).status == "unknown"

    # Moderate load_average drift stays compatible; severe contention jump becomes different.
    low_load = rec_a.model_copy(
        update={"logical_cores": 4, "load_average": (0.2, 0.2, 0.2), "cpu_utilization_pct": None}
    )
    mild_load = low_load.model_copy(update={"load_average": (1.5, 0.5, 0.3)})
    assert compare_environments(low_load, mild_load).status == "compatible"
    high_load = low_load.model_copy(update={"load_average": (5.0, 2.0, 1.0)})
    comp_load = compare_environments(low_load, high_load)
    assert comp_load.status == "different"
    assert any(d.field == "load_average" and d.kind == "hard" for d in comp_load.hard_differences)

    # Windows CPU utilization contention check (soft when mild, hard when saturated jump).
    win_quiet = rec_a.model_copy(update={"load_average": None, "cpu_utilization_pct": 15.0})
    win_mild = win_quiet.model_copy(update={"cpu_utilization_pct": 45.0})
    assert compare_environments(win_quiet, win_mild).status == "compatible"
    win_sat = win_quiet.model_copy(update={"cpu_utilization_pct": 97.0})
    comp_win = compare_environments(win_quiet, win_sat)
    assert comp_win.status == "different"
    assert any(
        d.field == "cpu_utilization_pct" and d.kind == "hard" for d in comp_win.hard_differences
    )


def test_store_baselines_supersession_crash_and_validate(tmp_path: Path) -> None:
    caliper_dir = tmp_path / ".caliper"
    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()
    (caliper_dir / "config.yaml").write_text(
        yaml.safe_dump(CaliperConfig().model_dump(mode="json")), encoding="utf-8"
    )
    store = BenchmarkStore(storage)

    # Non-completed run cannot become baseline
    r_fail, raw_fail = _make_run(generate_id("run"), [10.0] * 25, status=BenchmarkStatus.FAILED)
    store.save_run(r_fail, raw_fail)
    with pytest.raises(BaselineError, match="completed"):
        store.save_baseline(r_fail)

    r1, raw1 = _make_run(generate_id("run"), [10.0 + (i % 3) * 0.1 for i in range(25)])
    store.save_run(r1, raw1)
    b1 = store.save_baseline(r1)
    with pytest.raises(BaselineExistsError):
        store.save_baseline(r1, replace=False)

    r2, raw2 = _make_run(generate_id("run"), [9.0 + (i % 3) * 0.1 for i in range(25)])
    store.save_run(r2, raw2)
    b2 = store.save_baseline(r2, replace=True)
    assert b2.supersedes == b1.id
    assert len(store.list_baselines("micro")) == 2
    assert store.get_current_baseline("micro") == b2

    # Validate passes on clean store
    res_ok = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert res_ok.exit_code == 0

    # Mutate stored raw sample -> validate catches mismatch & baseline hash mismatch
    rp1 = store.raw_path(r1.id, "duration_ms")
    mutated = json.loads(rp1.read_text(encoding="utf-8"))
    mutated["samples"][0] = 9999.0
    rp1.write_text(json.dumps(mutated), encoding="utf-8")

    res_bad = runner.invoke(app, ["--project", str(tmp_path), "validate", "--json"])
    assert res_bad.exit_code == int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)
    err_payload = json.loads(res_bad.stdout)
    assert any("does not match recomputed" in e for e in err_payload["data_errors"])
    assert any("hash mismatch" in e for e in err_payload["data_errors"])

    # Simulate crash between raw and summary -> orphaned raw detected
    orphan_dir = store.raw_dir("run-crashed1234")
    orphan_dir.mkdir(parents=True)
    (orphan_dir / "duration_ms.json").write_text(
        json.dumps(
            RawMetricSamples(
                benchmark_id="run-crashed1234", metric="duration_ms", unit="ms", samples=[1.0]
            ).model_dump(mode="json")
        ),
        encoding="utf-8",
    )
    issues = store.validate_runs_and_baselines()
    assert any("orphaned raw sample directory" in i for i in issues)


def test_informational_comparison_contains_no_verdict_language() -> None:
    r1, _ = _make_run("run-111111", [10.0] * 25)
    r2, _ = _make_run("run-222222", [12.0] * 25)
    comp = compare_runs(r1, r2)
    assert comp.definition_fingerprint_match is True
    assert len(comp.metrics) == 1
    assert "20.00% higher" in comp.metrics[0].neutral_description

    serialized = json.dumps(comp.model_dump(mode="json"))
    for forbidden in ("PASS", "FAIL", "WARNING", "INCONCLUSIVE", "BLOCKED"):
        assert not re.search(rf"\b{forbidden}\b", serialized)
