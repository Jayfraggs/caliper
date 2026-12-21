"""Tests for L2: JMH, BenchmarkDotNet, JFR (fixture + live JDK 21), and dotnet-trace."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from caliper.benchmarking.adapters import (
    AdapterRegistry,
    BenchmarkDotNetAdapter,
    JmhAdapter,
)
from caliper.benchmarking.models import (
    BenchmarkAdapterName,
    BenchmarkDefinition,
    SamplingPlan,
    SamplingValue,
)
from caliper.profiling.adapters import (
    DotnetTraceAdapter,
    JfrAdapter,
    ProfilerRegistry,
    parse_speedscope_json,
)
from caliper.profiling.models import ParseStatus, ProfileMode


def _dummy_plan(warmup: int = 3, iters: int = 5) -> SamplingPlan:
    return SamplingPlan(
        warmup_iterations=SamplingValue(value=warmup, source="default"),
        measurement_iterations=SamplingValue(value=iters, source="default"),
        minimum_samples=SamplingValue(value=1, source="default"),
    )


def test_l2_adapters_registered() -> None:
    breg = AdapterRegistry()
    assert breg.get("jmh").real_tool_verified is False
    assert breg.get("benchmarkdotnet").real_tool_verified is False

    preg = ProfilerRegistry()
    assert preg.get("jfr").real_tool_verified is True
    assert preg.get("dotnet-trace").real_tool_verified is False


def test_jmh_adapter_modes_rawdata_and_alloc(tmp_path: Path) -> None:
    adapter = JmhAdapter()
    defn = BenchmarkDefinition(
        name="jmh-demo",
        adapter=BenchmarkAdapterName.JMH,
        command=["java", "-jar", "benchmarks.jar"],
    )
    inv = adapter.build_invocation(defn, _dummy_plan(2, 4), tmp_path, tmp_path)
    assert "-rf" in inv.argv and "json" in inv.argv
    assert "-wi" in inv.argv and "2" in inv.argv
    assert "-i" in inv.argv and "4" in inv.argv

    # thrpt mode with gc.alloc.rate.norm
    thrpt_doc = [
        {
            "benchmark": "com.example.Bench.work",
            "mode": "thrpt",
            "forks": 2,
            "warmupIterations": 2,
            "measurementIterations": 3,
            "jdkVersion": "21.0.13",
            "primaryMetric": {
                "scoreUnit": "ops/s",
                "rawData": [[100.0, 102.0, 101.0], [99.0, 100.5, 101.5]],
            },
            "secondaryMetrics": {
                "·gc.alloc.rate.norm": {
                    "scoreUnit": "B/op",
                    "score": 64.0,
                    "rawData": [[64.0, 64.0], [64.0, 64.0]],
                }
            },
        }
    ]
    parsed = adapter.parse(json.dumps(thrpt_doc), "", {})
    assert parsed.metadata["direction"] == "higher_is_better"
    assert parsed.metrics["jmh_score"].unit == "ops/s"
    assert len(parsed.metrics["jmh_score"].samples) == 6
    assert parsed.metrics["allocation_bytes_per_op"].samples == [64.0, 64.0, 64.0, 64.0]
    assert parsed.metadata["allocation_collected"] is True

    # avgt mode without gc profiler
    avgt_doc = [
        {
            "benchmark": "com.example.Bench.lat",
            "mode": "avgt",
            "primaryMetric": {"scoreUnit": "ns/op", "rawData": [[12.5, 13.0]]},
            "secondaryMetrics": {},
        }
    ]
    parsed_avgt = adapter.parse(json.dumps(avgt_doc), "", {})
    assert parsed_avgt.metadata["direction"] == "lower_is_better"
    assert "allocation_bytes_per_op" not in parsed_avgt.metrics
    assert parsed_avgt.metadata["allocation_collected"] is False


def test_benchmarkdotnet_adapter_isolates_workload_actual_and_memory(tmp_path: Path) -> None:
    adapter = BenchmarkDotNetAdapter()
    defn = BenchmarkDefinition(
        name="bdn-demo",
        adapter=BenchmarkAdapterName.BENCHMARK_DOTNET,
        command=["dotnet", "run"],
    )
    inv = adapter.build_invocation(defn, _dummy_plan(2, 5), tmp_path, tmp_path)
    assert "-c" in inv.argv and "Release" in inv.argv
    assert "--exporters" in inv.argv and "json" in inv.argv

    # Debug build error must raise actionable ValueError.
    with pytest.raises(ValueError, match="Release"):
        adapter.parse("", "Error: Assembly is non-optimized (Debug configuration).", {})

    report = {
        "Title": "DemoBench",
        "HostEnvironmentInfo": {"RuntimeVersion": ".NET 10.0.115", "DotNetCliVersion": "10.0.115"},
        "Benchmarks": [
            {
                "FullName": "Demo.Bench.Run",
                "Measurements": [
                    {
                        "IterationMode": "Workload",
                        "IterationStage": "Pilot",
                        "Operations": 100,
                        "Nanoseconds": 5000.0,
                    },
                    {
                        "IterationMode": "Workload",
                        "IterationStage": "Warmup",
                        "Operations": 100,
                        "Nanoseconds": 2500.0,
                    },
                    {
                        "IterationMode": "Overhead",
                        "IterationStage": "Actual",
                        "Operations": 100,
                        "Nanoseconds": 200.0,
                    },
                    {
                        "IterationMode": "Workload",
                        "IterationStage": "Actual",
                        "Operations": 100,
                        "Nanoseconds": 2000.0,
                    },
                    {
                        "IterationMode": "Workload",
                        "IterationStage": "Actual",
                        "Operations": 100,
                        "Nanoseconds": 2100.0,
                    },
                ],
                "Memory": {
                    "BytesAllocatedPerOperation": 128,
                    "Gen0Collections": 1,
                    "Gen1Collections": 0,
                    "Gen2Collections": 0,
                },
            }
        ],
    }
    parsed = adapter.parse(json.dumps(report), "", {})
    assert parsed.metrics["duration_ns_per_op"].samples == [20.0, 21.0]
    assert parsed.metrics["duration_ns_per_op"].warmup_samples == [25.0]
    assert parsed.metrics["allocation_bytes_per_op"].samples == [128.0]
    assert parsed.metrics["gen0collections"].samples == [1.0]
    assert parsed.metadata["excluded_measurement_counts"] == {
        "Workload/Pilot": 1,
        "Workload/Warmup": 1,
        "Overhead/Actual": 1,
    }


def test_dotnet_trace_and_shared_speedscope_parser() -> None:
    doc = {
        "shared": {
            "frames": [
                {"name": "Main", "file": "Program.cs", "line": 10},
                {"name": "HotLoop", "file": "Work.cs", "line": 42},
            ]
        },
        "profiles": [
            {
                "type": "sampled",
                "samples": [[0, 1], [0, 1], [0]],
                "weights": [1, 1, 1],
            }
        ],
    }
    shared_top = parse_speedscope_json(doc)
    assert shared_top[0].name == "HotLoop"
    assert shared_top[0].call_count == 2

    parsed = DotnetTraceAdapter().parse(json.dumps(doc), "", {})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.top_functions[0].name == "HotLoop"
    assert parsed.top_functions[0].location == "Work.cs:42"


@pytest.mark.skipif(
    shutil.which("javac") is None or shutil.which("java") is None or shutil.which("jfr") is None,
    reason="JDK javac/java/jfr not installed",
)
def test_jfr_adapter_real_tool(tmp_path: Path) -> None:
    src = tmp_path / "JfrDemo.java"
    src.write_text(
        "public class JfrDemo {\n"
        "  public static void main(String[] args) {\n"
        "    long sum = 0;\n"
        "    for (int i = 0; i < 50_000_000; i++) sum += i * 3L;\n"
        "    System.out.println(sum);\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    subprocess.run(["javac", str(src)], cwd=tmp_path, check=True)
    adapter = JfrAdapter()
    inv = adapter.build_invocation(
        ["java", "-cp", str(tmp_path), "JfrDemo"],
        ProfileMode.CPU,
        tmp_path,
        tmp_path,
    )
    subprocess.run(inv.argv, cwd=tmp_path, check=True, capture_output=True, text=True)
    jfr_file = inv.output_files["jfr_file"]
    assert jfr_file.is_file()

    jfr_json = tmp_path / "jfr.json"
    dump = subprocess.run(
        [
            "jfr",
            "print",
            "--json",
            "--events",
            "jdk.ExecutionSample,jdk.ObjectAllocationSample",
            str(jfr_file),
        ],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    jfr_json.write_text(dump.stdout, encoding="utf-8")
    parsed = adapter.parse("", "", {"jfr_json": jfr_json})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.metadata["tool"] == "jfr"
