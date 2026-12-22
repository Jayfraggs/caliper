"""Tests for T3: deterministic metrics, safe artifact globbing, gzip, and exact comparisons."""

from __future__ import annotations

from pathlib import Path

import pytest

from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkCategory,
    MetricSpec,
)
from caliper.benchmarking.size_adapter import (
    evaluate_deterministic_comparison,
    measure_artifact_glob,
    measure_deterministic_double,
    parse_size_threshold,
)


def test_parse_size_threshold_units() -> None:
    assert parse_size_threshold(1024) == 1024.0
    assert parse_size_threshold("250KiB") == 250 * 1024
    assert parse_size_threshold("1.5MiB") == 1.5 * 1024 * 1024
    assert parse_size_threshold("10KB") == 10_000.0
    with pytest.raises(ValueError, match="Unknown size unit"):
        parse_size_threshold("10ZB")


def test_measure_artifact_glob_safe_and_reproducible(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "app.js").write_bytes(b"console.log('hello');\n" * 200)
    (dist / "style.css").write_bytes(b"body{margin:0}\n" * 50)

    first = measure_artifact_glob(tmp_path, "dist/*")
    second = measure_artifact_glob(tmp_path, "dist/*")
    assert first == second
    assert first["file_count"] == 2.0
    assert first["gzip_bytes"] < first["size_bytes"]

    # Empty glob must error, never return 0.
    with pytest.raises(ValueError, match="matched no files"):
        measure_artifact_glob(tmp_path, "dist/*.wasm")

    # Absolute and traversal paths rejected.
    with pytest.raises(ValueError, match="project-relative"):
        measure_artifact_glob(tmp_path, "/etc/passwd")
    with pytest.raises(ValueError, match=r"\.\."):
        measure_artifact_glob(tmp_path, "../secret")

    # Symlink escaping project root rejected.
    outside = tmp_path.parent / f"{tmp_path.name}-outside.txt"
    outside.write_text("secret", encoding="utf-8")
    try:
        try:
            (dist / "escape.txt").symlink_to(outside)
        except OSError:
            pass  # Unprivileged symlinks may be disallowed on Windows runners.
        else:
            with pytest.raises(ValueError, match="escapes project root"):
                measure_artifact_glob(tmp_path, "dist/escape.txt")
    finally:
        outside.unlink(missing_ok=True)


def test_double_measure_determinism_check() -> None:
    series, flags = measure_deterministic_double(lambda: {"size_bytes": 1024.0})
    assert series == {"size_bytes": [1024.0]}
    assert flags == []

    calls = iter([{"size_bytes": 1024.0}, {"size_bytes": 1028.0}])
    nd_series, nd_flags = measure_deterministic_double(lambda: next(calls))
    assert nd_series == {"size_bytes": [1024.0, 1028.0]}
    assert nd_flags == ["non_deterministic_measurement"]


def test_evaluate_deterministic_comparison_thresholds_and_env() -> None:
    # 5% growth vs 3% fail threshold -> FAIL
    res = evaluate_deterministic_comparison(1000.0, 1050.0, warning_pct=2.0, fail_pct=3.0)
    assert res["verdict"] == "FAIL"
    assert res["delta_pct"] == 5.0
    assert res["summary_status"] == "not_applicable_deterministic"
    assert any("deterministic metric; no sampling" in r for r in res["reasons"])

    # Absolute threshold of 10KiB
    abs_fail = evaluate_deterministic_comparison(
        100_000.0,
        100_000.0 + parse_size_threshold("11KiB"),
        fail_abs=parse_size_threshold("10KiB"),
    )
    assert abs_fail["verdict"] == "FAIL"

    # Environment difference blocks FAIL
    diff_env = evaluate_deterministic_comparison(
        1000.0, 1500.0, fail_pct=3.0, env_status="different"
    )
    assert diff_env["verdict"] == "INCONCLUSIVE"

    # Enum / MetricSpec additions validate
    assert BenchmarkCategory.ARTIFACT == "artifact"
    assert BenchmarkAdapterName.SIZE == "size"
    assert MetricSpec(name="bundle.size_bytes", unit="B", deterministic=True).deterministic is True


def test_size_adapter_registered_and_budget_abs_units(tmp_path: Path) -> None:
    from caliper.benchmarking.adapters import AdapterRegistry
    from caliper.benchmarking.executor import BenchmarkExecutor
    from caliper.benchmarking.models import ArtifactSpec, BenchmarkDefinition
    from caliper.config import CaliperConfig
    from caliper.regression.models import PerformanceBudget

    assert AdapterRegistry().get("size").name == "size"

    budget = PerformanceBudget(
        benchmark="bundle",
        metric="bundle.size_bytes",
        warning_pct=2.0,
        failure_pct=5.0,
        warning_threshold_absolute="10KiB",  # type: ignore[arg-type]
        failure_threshold_absolute="20KiB",  # type: ignore[arg-type]
    )
    assert budget.warning_abs == 10 * 1024
    assert budget.failure_abs == 20 * 1024

    cal_dir = tmp_path / ".caliper"
    cal_dir.mkdir()
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "app.js").write_bytes(b"a" * 4096)

    import sys

    defn = BenchmarkDefinition(
        name="bundle-size",
        category=BenchmarkCategory.ARTIFACT,
        adapter=BenchmarkAdapterName.SIZE,
        command=[sys.executable, "-c", "pass"],
        artifacts=[ArtifactSpec(name="bundle", path="dist/*.js")],
        minimum_samples=1,
        measurement_iterations=1,
        warmup_iterations=0,
    )
    run = BenchmarkExecutor(tmp_path, CaliperConfig()).run_definition(defn, project_id="proj-size")
    assert run.status.value == "completed"
    assert run.summaries["bundle.size_bytes"].median == 4096.0
    assert run.summaries["bundle.file_count"].median == 1.0
