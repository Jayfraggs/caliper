"""Tests for L3: Go test -bench, Go pprof, Google Benchmark, and Valgrind callgrind."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from caliper.benchmarking.adapters import (
    AdapterRegistry,
    GoogleBenchmarkAdapter,
    GoTestBenchAdapter,
)
from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkDefinition,
    SamplingPlan,
    SamplingValue,
)
from caliper.profiling.adapters import (
    GoPprofAdapter,
    ProfilerRegistry,
    ValgrindCallgrindAdapter,
)
from caliper.profiling.models import ParseStatus, ProfileMode


def _dummy_plan(iters: int = 3) -> SamplingPlan:
    return SamplingPlan(
        warmup_iterations=SamplingValue(value=0, source="default"),
        measurement_iterations=SamplingValue(value=iters, source="default"),
        minimum_samples=SamplingValue(value=1, source="default"),
    )


def test_l3_adapters_registered() -> None:
    breg = AdapterRegistry()
    assert breg.get("go-test-bench").real_tool_verified is True
    assert breg.get("google-benchmark").real_tool_verified is False

    preg = ProfilerRegistry()
    assert preg.get("go-pprof").real_tool_verified is True
    assert preg.get("valgrind").real_tool_verified is False


def test_go_test_bench_text_and_json_parse() -> None:
    adapter = GoTestBenchAdapter()
    classic = (
        "goos: linux\n"
        "BenchmarkAdd-4   1000000   123.4 ns/op   16 B/op   1 allocs/op\n"
        "BenchmarkAdd-4   1000000   125.0 ns/op   16 B/op   1 allocs/op\n"
    )
    parsed = adapter.parse(classic, "", {})
    assert parsed.metrics["ns_op"].samples == [123.4, 125.0]
    assert parsed.metrics["bytes_per_op"].samples == [16.0, 16.0]
    assert parsed.metrics["allocs_per_op"].samples == [1.0, 1.0]
    assert parsed.metadata["allocation_collected"] is True


@pytest.mark.skipif(shutil.which("go") is None, reason="go not installed")
def test_go_bench_and_pprof_real_tool(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text(
        "module example.com/caliperdemo\n\ngo 1.21\n", encoding="utf-8"
    )
    (tmp_path / "demo_test.go").write_text(
        "package demo\n"
        'import "testing"\n'
        "func work(n int) int {\n"
        "  s := 0\n"
        "  for i := 0; i < n; i++ { s += i * 3 }\n"
        "  return s\n"
        "}\n"
        "func BenchmarkWork(b *testing.B) {\n"
        "  for i := 0; i < b.N; i++ { _ = work(1000) }\n"
        "}\n",
        encoding="utf-8",
    )
    adapter = GoTestBenchAdapter()
    defn = BenchmarkDefinition(
        name="go-demo",
        adapter=BenchmarkAdapterName.GO_TEST_BENCH,
        command=["go", "."],
    )
    inv = adapter.build_invocation(defn, _dummy_plan(iters=3), tmp_path, tmp_path)
    res = subprocess.run(inv.argv, cwd=tmp_path, capture_output=True, text=True, check=True)
    parsed = adapter.parse(res.stdout, res.stderr, {})
    assert len(parsed.metrics["ns_op"].samples) == 3

    # Real pprof capture + `go tool pprof -top`
    pprof_ad = GoPprofAdapter()
    pinv = pprof_ad.build_invocation(["."], ProfileMode.CPU, tmp_path, tmp_path)
    subprocess.run(pinv.argv, cwd=tmp_path, capture_output=True, text=True, check=True)
    pprof_file = pinv.output_files["pprof_file"]
    assert pprof_file.is_file()

    top_res = subprocess.run(
        ["go", "tool", "pprof", "-top", str(pprof_file)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    )
    pparsed = pprof_ad.parse(top_res.stdout, top_res.stderr, {})
    assert pparsed.parse_status == ParseStatus.PARSED
    assert len(pparsed.top_functions) >= 1


def test_google_benchmark_repetitions_debug_and_scaling(tmp_path: Path) -> None:
    adapter = GoogleBenchmarkAdapter()
    defn = BenchmarkDefinition(
        name="gbench-demo",
        adapter=BenchmarkAdapterName.GOOGLE_BENCHMARK,
        command=["./build/my_bench"],
    )
    inv = adapter.build_invocation(defn, _dummy_plan(iters=4), tmp_path, tmp_path)
    assert "--benchmark_format=json" in inv.argv
    assert "--benchmark_repetitions=4" in inv.argv

    doc = {
        "context": {
            "library_build_type": "debug",
            "cpu_scaling_enabled": True,
            "load_avg": [0.5, 0.4, 0.3],
        },
        "benchmarks": [
            {
                "name": "BM_Sort",
                "run_type": "iteration",
                "time_unit": "ns",
                "real_time": 100.0,
                "cpu_time": 98.0,
            },
            {
                "name": "BM_Sort",
                "run_type": "iteration",
                "time_unit": "ns",
                "real_time": 105.0,
                "cpu_time": 102.0,
            },
            {
                "name": "BM_Sort_mean",
                "run_type": "aggregate",
                "aggregate_name": "mean",
                "time_unit": "ns",
                "real_time": 102.5,
                "cpu_time": 100.0,
            },
        ],
    }
    parsed = adapter.parse(json.dumps(doc), "", {})
    assert parsed.metrics["real_time"].samples == [100.0, 105.0]
    assert parsed.metrics["cpu_time"].samples == [98.0, 102.0]
    assert parsed.metadata["aggregate_count"] == 1
    assert "debug_build" in parsed.metadata["blocking_flags"]
    assert any("BLOCKING" in w for w in parsed.warnings)
    assert any("scaling" in w.lower() for w in parsed.warnings)


def test_valgrind_callgrind_fixture_parse() -> None:
    sample = (
        "# callgrind format\n"
        "events: Ir\n"
        "fn=hot_loop\n"
        "10 50000\n"
        "cfn=helper\n"
        "calls=100 20\n"
        "20 12000\n"
        "fn=main\n"
        "5 1000\n"
    )
    parsed = ValgrindCallgrindAdapter().parse(sample, "", {})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.top_functions[0].name == "hot_loop"
    assert parsed.top_functions[0].call_count == 50000
    assert any("20x" in w for w in parsed.warnings)
