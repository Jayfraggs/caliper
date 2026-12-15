"""Tests for P4 benchmark executor, adapters (real-tool + fixture), lock, and CLI."""

from __future__ import annotations

import json
import multiprocessing
import shutil
import sys
from pathlib import Path, PureWindowsPath

import pytest
import yaml
from typer.testing import CliRunner

from caliper.benchmarking import (
    AdapterRegistry,
    BenchmarkAdapterName,
    BenchmarkDefinition,
    BenchmarkExecutor,
    BenchmarkJsAdapter,
    BenchmarkStatus,
    BenchmarkStore,
    CriterionAdapter,
    recover_interrupted_runs,
    resolve_sampling_plan,
)
from caliper.benchmarking.adapters import format_node_options_with_hook
from caliper.cli import app
from caliper.config import CaliperConfig
from caliper.models import ExitCode
from caliper.storage import FileLock, JsonStorage

FIXTURES = Path(__file__).resolve().parent / "fixtures"
runner = CliRunner()


def _init_proj(tmp_path: Path) -> CaliperConfig:
    res = runner.invoke(app, ["--project", str(tmp_path), "init"])
    assert res.exit_code == 0
    return CaliperConfig()


def _write_def(proj: Path, defn: BenchmarkDefinition) -> Path:
    p = proj / ".caliper" / "benchmarks" / "definitions" / f"{defn.name}.yaml"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(yaml.safe_dump(defn.model_dump(mode="json"), sort_keys=False), encoding="utf-8")
    return p


@pytest.mark.realtool
def test_real_generic_and_node_protocol_adapters(tmp_path: Path) -> None:
    cfg = _init_proj(tmp_path)
    ex = BenchmarkExecutor(tmp_path, cfg)

    # Generic adapter with known ~5ms sleep
    d_gen = BenchmarkDefinition(
        name="gen-sleep",
        adapter=BenchmarkAdapterName.GENERIC,
        command=[sys.executable, "-c", "import time; time.sleep(0.005)"],
        warmup_iterations=1,
        measurement_iterations=6,
        minimum_samples=5,
        suite=["core"],
    )
    run_gen = ex.run_definition(d_gen, project_id="proj-1")
    assert run_gen.status == BenchmarkStatus.COMPLETED
    assert run_gen.summaries["duration_ms"].count == 6
    assert (run_gen.summaries["duration_ms"].median or 0) >= 4.0
    assert ex.store.raw_path(run_gen.id, "duration_ms").is_file()

    # Node protocol adapter
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    node_script = FIXTURES / "bench-node" / "bench_proto.js"
    (tmp_path / "bench_proto.js").write_text(
        node_script.read_text(encoding="utf-8"), encoding="utf-8"
    )
    d_node = BenchmarkDefinition(
        name="node-proto",
        adapter=BenchmarkAdapterName.NODE_PROTOCOL,
        command=["node", "bench_proto.js"],
        warmup_iterations=2,
        measurement_iterations=8,
        minimum_samples=5,
    )
    run_node = ex.run_definition(d_node, project_id="proj-1")
    assert run_node.status == BenchmarkStatus.COMPLETED
    assert run_node.summaries["duration_ms"].count == 8


@pytest.mark.realtool
def test_real_pytest_benchmark_adapter(tmp_path: Path) -> None:
    import importlib.util

    if importlib.util.find_spec("pytest_benchmark") is None:
        pytest.skip("pytest-benchmark not installed")
    cfg = _init_proj(tmp_path)
    src = FIXTURES / "bench-pytest" / "test_bench.py"
    (tmp_path / "test_bench.py").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    ex = BenchmarkExecutor(tmp_path, cfg)
    defn = BenchmarkDefinition(
        name="pybench",
        adapter=BenchmarkAdapterName.PYTEST_BENCHMARK,
        command=[sys.executable, "-m", "pytest", "test_bench.py"],
        measurement_iterations=10,
        minimum_samples=10,
    )
    run = ex.run_definition(defn, project_id="proj-1")
    assert run.status == BenchmarkStatus.COMPLETED
    assert run.sampling_plan.adapter_honor_mode == "minimum"
    assert run.summaries["duration_ms"].count >= 10
    assert (run.summaries["duration_ms"].median or 0) >= 1.5


@pytest.mark.realtool
def test_real_pyperf_adapter(tmp_path: Path) -> None:
    import importlib.util

    if importlib.util.find_spec("pyperf") is None:
        pytest.skip("pyperf not installed")
    cfg = _init_proj(tmp_path)
    src = FIXTURES / "bench-pyperf" / "bench_pyperf.py"
    (tmp_path / "bench_pyperf.py").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    ex = BenchmarkExecutor(tmp_path, cfg)
    defn = BenchmarkDefinition(
        name="pyperf-bench",
        adapter=BenchmarkAdapterName.PYPERF,
        command=[sys.executable, "bench_pyperf.py"],
        warmup_iterations=1,
        measurement_iterations=6,
        minimum_samples=6,
    )
    run = ex.run_definition(defn, project_id="proj-1")
    assert run.status == BenchmarkStatus.COMPLETED
    assert run.sampling_plan.adapter_honor_mode == "exact"
    assert run.summaries["duration_ms"].count == 6
    assert (run.summaries["duration_ms"].median or 0) >= 1.5


def test_criterion_and_benchmarkjs_fixture_parsing(tmp_path: Path) -> None:
    # Criterion fixture parsing
    crit_home = tmp_path / "crit"
    sample_dir = crit_home / "fib" / "new"
    sample_dir.mkdir(parents=True)
    (sample_dir / "sample.json").write_text(
        json.dumps({"iters": [10.0, 10.0], "times": [5_000_000.0, 6_000_000.0]}),
        encoding="utf-8",
    )
    (sample_dir / "benchmark.json").write_text(json.dumps({"full_id": "fib/10"}), encoding="utf-8")
    crit = CriterionAdapter()
    parsed_c = crit.parse("", "", {"criterion_home": crit_home})
    assert parsed_c.metrics["duration_ms"].samples == [0.5, 0.6]
    assert parsed_c.metadata["criterion_benchmark_id"] == "fib/10"

    # benchmark.js fixture parsing & cross-platform quoting
    win_hook = PureWindowsPath(r"C:\My Repo\artifacts\caliper_bmjs_hook.cjs")
    quoted = format_node_options_with_hook(Path(str(win_hook)))
    assert '--require "' in quoted
    assert "My Repo" in quoted

    bm_out = tmp_path / "bm.json"
    bm_out.write_text(
        json.dumps([{"name": "add", "samples_ms": [0.1, 0.2, 0.3]}]), encoding="utf-8"
    )
    bm = BenchmarkJsAdapter()
    parsed_b = bm.parse("", "", {"json": bm_out})
    assert parsed_b.metrics["duration_ms"].samples == [0.1, 0.2, 0.3]


def test_correctness_gate_safety_insufficient_timeout_unavailable_and_lock(tmp_path: Path) -> None:
    _init_proj(tmp_path)
    canary = tmp_path / "MEASURED_CANARY"

    # 1. Correctness failure -> exit 5, measurement never runs
    d_corr = BenchmarkDefinition(
        name="corr-fail",
        command=[sys.executable, "-c", f"open({str(canary)!r}, 'w').write('x')"],
        correctness_command=[sys.executable, "-c", "import sys; sys.exit(1)"],
        measurement_iterations=5,
        minimum_samples=5,
    )
    _write_def(tmp_path, d_corr)
    res_corr = runner.invoke(app, ["--project", str(tmp_path), "benchmark", "--name", "corr-fail"])
    assert res_corr.exit_code == int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)
    assert not canary.exists()

    # 2. Insufficient samples -> exit 6
    d_insuff = BenchmarkDefinition(
        name="insuff",
        command=[sys.executable, "-c", "pass"],
        warmup_iterations=0,
        measurement_iterations=3,
        minimum_samples=10,
    )
    _write_def(tmp_path, d_insuff)
    res_ins = runner.invoke(app, ["--project", str(tmp_path), "benchmark", "--name", "insuff"])
    assert res_ins.exit_code == int(ExitCode.INCONCLUSIVE)

    # 3. Safety blocked -> exit 7
    d_unsafe = BenchmarkDefinition(
        name="unsafe",
        command=["rm", "-rf", "/tmp/nope"],
        measurement_iterations=1,
        minimum_samples=1,
    )
    _write_def(tmp_path, d_unsafe)
    res_safe = runner.invoke(app, ["--project", str(tmp_path), "benchmark", "--name", "unsafe"])
    assert res_safe.exit_code == int(ExitCode.SAFETY_BLOCKED)

    # 4. Unavailable tool -> exit 8
    ex = BenchmarkExecutor(tmp_path, CaliperConfig())
    # Force an unavailable adapter in a custom registry
    reg = AdapterRegistry()
    orig_detect = reg.get("criterion").detect
    from caliper.models import CapabilityResult, CapabilityStatus

    reg.get("criterion").detect = lambda: CapabilityResult(  # type: ignore[method-assign]
        name="criterion", category="benchmark", status=CapabilityStatus.UNAVAILABLE, reason="absent"
    )
    _write_def(
        tmp_path,
        BenchmarkDefinition(
            name="no-crit", adapter=BenchmarkAdapterName.CRITERION, command=["cargo", "bench"]
        ),
    )
    try:
        from caliper.benchmarking import AdapterUnavailableError

        with pytest.raises(AdapterUnavailableError):
            ex_custom = BenchmarkExecutor(tmp_path, CaliperConfig(), registry=reg)
            ex_custom.run_definition(
                BenchmarkDefinition(
                    name="no-crit",
                    adapter=BenchmarkAdapterName.CRITERION,
                    command=["cargo", "bench"],
                ),
                project_id="proj-1",
            )
    finally:
        reg.get("criterion").detect = orig_detect  # type: ignore[method-assign]

    # 5. Timeout -> exit 3
    d_to = BenchmarkDefinition(
        name="timeout-test",
        command=[sys.executable, "-c", "import time; time.sleep(2)"],
        warmup_iterations=0,
        measurement_iterations=2,
        minimum_samples=2,
        timeout_seconds=1,
    )
    _write_def(tmp_path, d_to)
    res_to = runner.invoke(app, ["--project", str(tmp_path), "benchmark", "--name", "timeout-test"])
    assert res_to.exit_code == int(ExitCode.EXECUTION_FAILURE)

    # 6. Run lock contention -> exit 9
    lock_path = tmp_path / ".caliper" / "cache" / "run.lock"
    ctx = multiprocessing.get_context("spawn")
    ready = ctx.Event()
    release = ctx.Event()
    proc = ctx.Process(target=_hold_run_lock, args=(str(lock_path), ready, release))
    proc.start()
    try:
        assert ready.wait(timeout=5)
        res_lock = runner.invoke(app, ["--project", str(tmp_path), "benchmark", "--name", "insuff"])
        assert res_lock.exit_code == int(ExitCode.RUN_LOCK_HELD)
    finally:
        release.set()
        proc.join(timeout=5)

    # 7. Interrupted crash recovery
    running_dir = tmp_path / ".caliper" / "cache" / "running"
    running_dir.mkdir(parents=True, exist_ok=True)
    plan = resolve_sampling_plan(d_insuff, CaliperConfig())
    (running_dir / "run-crashed999.json").write_text(
        json.dumps(
            {
                "id": "run-crashed999",
                "project_id": "proj-1",
                "definition_name": "insuff",
                "definition_fingerprint": d_insuff.canonical_fingerprint(),
                "sampling_plan": plan.model_dump(mode="json"),
                "environment_id": "env-1",
                "started_at": "2026-12-15T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )
    rec = recover_interrupted_runs(JsonStorage(tmp_path / ".caliper"))
    assert "run-crashed999" in rec
    assert BenchmarkStore(JsonStorage(tmp_path / ".caliper")).get_run("run-crashed999").status == (
        BenchmarkStatus.INTERRUPTED
    )
    _ = ex


def _hold_run_lock(lock_path_str: str, ready: object, release: object) -> None:
    with FileLock(Path(lock_path_str), timeout_seconds=5.0):
        ready.set()  # type: ignore[attr-defined]
        release.wait(timeout=5)  # type: ignore[attr-defined]


def test_benchmark_and_baseline_cli_workflow(tmp_path: Path) -> None:
    _init_proj(tmp_path)

    # benchmark new + dry-run + suite run + baseline create + compare
    res_new = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "fast-echo",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
        ],
    )
    assert res_new.exit_code == 0

    res_dry = runner.invoke(
        app,
        ["--project", str(tmp_path), "benchmark", "--name", "fast-echo", "--dry-run", "--json"],
    )
    assert res_dry.exit_code == 0
    assert json.loads(res_dry.stdout)["dry_run"] is True

    # Run via bare `caliper benchmark --suite core`
    res_run1 = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "--suite",
            "core",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
    )
    assert res_run1.exit_code == 0
    run1_id = json.loads(res_run1.stdout)["results"][0]["run"]["id"]

    # Create baseline
    res_base = runner.invoke(
        app, ["--project", str(tmp_path), "baseline", "create", run1_id, "--json"]
    )
    assert res_base.exit_code == 0

    # Run via `benchmark run` alias and compare
    res_run2 = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "fast-echo",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
    )
    assert res_run2.exit_code == 0
    run2_id = json.loads(res_run2.stdout)["results"][0]["run"]["id"]

    res_cmp = runner.invoke(
        app, ["--project", str(tmp_path), "benchmark", "compare", run1_id, run2_id, "--json"]
    )
    assert res_cmp.exit_code == 0

    res_ad = runner.invoke(app, ["benchmark", "adapters", "--json"])
    assert res_ad.exit_code == 0
    names = {a["name"] for a in json.loads(res_ad.stdout)["adapters"]}
    assert {
        "generic",
        "pytest-benchmark",
        "pyperf",
        "criterion",
        "benchmarkjs",
        "go-test-bench",
    }.issubset(names)
