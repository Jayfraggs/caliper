"""Tests covering V2.x backlog wiring items (G4, G5, T1, T2, T4, I2, I4)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkCategory,
    BenchmarkDefinition,
    BenchmarkStatus,
    LoadTestSpec,
)
from caliper.benchmarking.store import BenchmarkStore
from caliper.cli import app
from caliper.cli.review import _find_transitive_benchmark_hits
from caliper.config import CaliperConfig
from caliper.execution.process_metrics import build_process_metrics_from_windows_values
from caliper.storage import JsonStorage

runner = CliRunner()


def test_calibrate_benchmark_and_store_exclusion(tmp_path: Path) -> None:
    assert runner.invoke(app, ["--project", str(tmp_path), "init"]).exit_code == 0
    script = tmp_path / "fast.py"
    script.write_text("print('ok')\n", encoding="utf-8")
    def_path = tmp_path / ".caliper" / "benchmarks" / "definitions" / "fast.yaml"
    def_path.parent.mkdir(parents=True, exist_ok=True)
    def_path.write_text(
        "name: fast\n"
        "adapter: generic\n"
        f"command: ['{sys.executable}', '{script}']\n"
        "warmup_iterations: 0\n"
        "measurement_iterations: 3\n"
        "minimum_samples: 1\n",
        encoding="utf-8",
    )

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "calibrate",
            "--benchmark",
            "fast",
            "--pairs",
            "3",
            "--yes",
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    cal = data["calibration"]
    assert cal["kind"] == "benchmark"
    assert len(cal["run_ids"]) == 6
    assert "duration_ms" in cal["metrics"]

    store = BenchmarkStore(JsonStorage(tmp_path / ".caliper"))
    assert store.list_runs(definition_name="fast") == []
    assert len(store.list_runs(definition_name="fast", include_calibration=True)) == 6


def test_executor_managed_server_failure_maps_to_failed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from caliper.benchmarking.executor import BenchmarkExecutor
    from caliper.benchmarking.load_lifecycle import LoadServerError

    cal_dir = tmp_path / ".caliper"
    cal_dir.mkdir(parents=True)
    cfg = CaliperConfig()

    def _boom(*_args: Any, **_kwargs: Any) -> Any:
        raise LoadServerError("port busy", kind="port_conflict")

    monkeypatch.setattr("caliper.benchmarking.load_lifecycle.managed_server", _boom)

    class _FakeLoadAdapter:
        name = "autocannon"
        sampling_honor_mode = "exact"
        warmup_note = ""
        real_tool_verified = False

        def detect(self) -> Any:
            from caliper.models import CapabilityResult, CapabilityStatus

            return CapabilityResult(
                name="autocannon",
                category="benchmark",
                status=CapabilityStatus.AVAILABLE,
                reason="stubbed",
            )

        def build_invocation(self, *_args: Any, **_kwargs: Any) -> Any:
            from caliper.benchmarking.adapters.base import AdapterInvocation

            return AdapterInvocation(argv=("echo", "ok"))

    class _FakeRegistry:
        def get(self, _name: str) -> Any:
            return _FakeLoadAdapter()

    defn = BenchmarkDefinition(
        name="load-fail",
        category=BenchmarkCategory.LOAD,
        adapter=BenchmarkAdapterName.AUTOCANNON,
        command=["echo", "ok"],
        load=LoadTestSpec(
            target_url="http://127.0.0.1:18080/health",
            server_command=[sys.executable, "-c", "import time; time.sleep(5)"],
            ready_probe_tcp_port=18080,
            duration_seconds=5,
        ),
    )
    run = BenchmarkExecutor(tmp_path, cfg, registry=_FakeRegistry()).run_definition(  # type: ignore[arg-type]
        defn, project_id="proj-test", approval_token="network_access:load_test:127.0.0.1"
    )
    assert run.status == BenchmarkStatus.FAILED
    assert run.adapter_metadata["server_error_kind"] == "port_conflict"


def test_benchmark_ab_persists_run_pair(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=tmp_path, check=True)
    script = tmp_path / "work.py"
    script.write_text("print('ok')\n", encoding="utf-8")
    subprocess.run(["git", "add", "work.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=tmp_path, check=True, capture_output=True)

    assert runner.invoke(app, ["--project", str(tmp_path), "init"]).exit_code == 0
    def_path = tmp_path / ".caliper" / "benchmarks" / "definitions" / "abwork.yaml"
    def_path.parent.mkdir(parents=True, exist_ok=True)
    def_path.write_text(
        f"name: abwork\nadapter: generic\ncommand: ['{sys.executable}', 'work.py']\n",
        encoding="utf-8",
    )

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "ab",
            "--name",
            "abwork",
            "--baseline-ref",
            "HEAD",
            "--candidate-ref",
            "WORKTREE",
            "--rounds",
            "2",
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    ab = json.loads(res.stdout)["ab"]
    store = BenchmarkStore(JsonStorage(tmp_path / ".caliper"))
    run_a = store.get_run(ab["baseline_run_id"])
    run_b = store.get_run(ab["candidate_run_id"])
    assert run_a.ab_group_id == ab["id"] and run_a.side == "A"
    assert run_b.ab_group_id == ab["id"] and run_b.side == "B"
    assert run_a.ref == "HEAD" and run_b.ref == "WORKTREE"
    assert run_a.adapter_metadata["resolved_sha"]


@pytest.mark.skipif(
    not Path("/proc/self/statm").exists(), reason="requires Linux /proc/<pid>/statm"
)
def test_leakcheck_max_rss_bytes_ceiling_kills_process(tmp_path: Path) -> None:
    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "leakcheck",
            "--duration",
            "2.0",
            "--interval",
            "0.05",
            "--max-rss-bytes",
            "1024",
            "--json",
            "--",
            sys.executable,
            "-c",
            "import time; time.sleep(5)",
        ],
    )
    assert res.exit_code == 3
    payload = json.loads(res.stdout)
    assert payload["memory_limit_exceeded"] is True
    assert payload["result"]["status"] == "memory_limit_exceeded"


def test_leakcheck_max_rss_bytes_ceiling_mocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("caliper.analysis.leak_check.sample_pid_rss_bytes", lambda _pid: 8192)
    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "leakcheck",
            "--duration",
            "2.0",
            "--interval",
            "0.05",
            "--max-rss-bytes",
            "1024",
            "--json",
            "--",
            sys.executable,
            "-c",
            "import time; time.sleep(5)",
        ],
    )
    assert res.exit_code == 3
    payload = json.loads(res.stdout)
    assert payload["memory_limit_exceeded"] is True
    assert payload["result"]["status"] == "memory_limit_exceeded"


def test_review_transitive_import_graph(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "leaf.py").write_text("VALUE = 1\n", encoding="utf-8")
    (tmp_path / "src" / "mid.py").write_text("from leaf import VALUE\n", encoding="utf-8")
    entry = tmp_path / "bench_entry.py"
    entry.write_text("from mid import VALUE\n", encoding="utf-8")

    hits = _find_transitive_benchmark_hits(tmp_path, [entry], {"src/leaf.py"})
    assert len(hits) == 1
    assert hits[0][0] == "src/leaf.py"
    assert hits[0][1] == "bench_entry.py -> src/mid.py -> src/leaf.py"


def test_windows_process_metrics_normalization() -> None:
    pm = build_process_metrics_from_windows_values(
        user_time_100ns=15_000_000,  # 1.5s
        kernel_time_100ns=5_000_000,  # 0.5s
        peak_working_set_bytes=64 * 1024 * 1024,
        wall_seconds=1.0,
    )
    assert pm.cpu_user_seconds == pytest.approx(1.5)
    assert pm.cpu_system_seconds == pytest.approx(0.5)
    assert pm.cpu_utilisation == pytest.approx(2.0)
    assert pm.peak_rss_bytes == 64 * 1024 * 1024
    assert pm.rss_unit_source == "win32_peak_working_set_bytes"
    assert pm.voluntary_ctx_switches is None


def test_cli_lazy_import_skips_benchmarking_on_version() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, caliper.cli; "
                "assert 'caliper.benchmarking' not in sys.modules; "
                "assert 'pydantic' not in sys.modules; "
                "print('lazy-ok')"
            ),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "lazy-ok"
