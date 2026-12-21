"""JMH (Java Microbenchmark Harness) benchmark adapter (L2, fixture-tested)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus

_MODE_DIRECTION: dict[str, str] = {
    "thrpt": "higher_is_better",
    "avgt": "lower_is_better",
    "sample": "lower_is_better",
    "ss": "lower_is_better",
}


class JmhAdapter(BenchmarkAdapter):
    """Adapter for JMH JSON reports (`-rf json -rff <file>`)."""

    name = "jmh"
    category_support = "native"
    required_tools = ("java",)
    sampling_honor_mode = "exact"
    warmup_note = (
        "JMH runs warmup iterations (`-wi`) before measurement iterations (`-i`) in each fork "
        "(`-f`) for JIT compilation warmup. Raw samples are iteration scores, not per-call times."
    )
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        java_exe = find_executable("java")
        if java_exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="java executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": False},
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found java at {java_exe} (JMH jar not live-verified in this environment).",
            detail={"implemented": True, "real_tool_verified": False},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = work_dir
        out_json = artifact_dir / "jmh-result.json"
        argv = [
            *definition.command,
            "-rf",
            "json",
            "-rff",
            str(out_json),
            "-wi",
            str(plan.warmup_iterations.value),
            "-i",
            str(plan.measurement_iterations.value),
        ]
        return AdapterInvocation(argv=tuple(argv), output_files={"jmh_json": out_json})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = stderr
        out_path = output_files.get("jmh_json")
        raw_text = (
            out_path.read_text(encoding="utf-8")
            if out_path is not None and out_path.exists()
            else stdout
        )
        entries: list[dict[str, Any]] = json.loads(raw_text)
        if not entries:
            raise ValueError("JMH JSON report is empty.")

        first = entries[0]
        mode = str(first.get("mode", "")).lower()
        direction = _MODE_DIRECTION.get(mode, "lower_is_better")
        primary = first.get("primaryMetric", {})
        unit = str(primary.get("scoreUnit", "unknown"))

        samples: list[float] = []
        raw_data = primary.get("rawData", [])
        for fork_vals in raw_data:
            if isinstance(fork_vals, list):
                samples.extend(float(v) for v in fork_vals)
            elif isinstance(fork_vals, (int, float)):
                samples.append(float(fork_vals))

        metrics: dict[str, MetricSeries] = {
            "jmh_score": MetricSeries(unit=unit, samples=samples, clock="jmh_iteration"),
        }

        secondary: dict[str, Any] = first.get("secondaryMetrics", {})
        alloc_metric = secondary.get("·gc.alloc.rate.norm") or secondary.get("gc.alloc.rate.norm")
        alloc_collected = False
        if isinstance(alloc_metric, dict):
            alloc_samples: list[float] = []
            for fork_vals in alloc_metric.get("rawData", []):
                if isinstance(fork_vals, list):
                    alloc_samples.extend(float(v) for v in fork_vals)
                elif isinstance(fork_vals, (int, float)):
                    alloc_samples.append(float(fork_vals))
            if not alloc_samples and alloc_metric.get("score") is not None:
                alloc_samples = [float(alloc_metric["score"])]
            if alloc_samples:
                metrics["allocation_bytes_per_op"] = MetricSeries(
                    unit=str(alloc_metric.get("scoreUnit", "B/op")),
                    samples=alloc_samples,
                    clock="jmh_gc_profiler",
                )
                alloc_collected = True

        warnings = [
            "JMH rawData samples are iteration scores per fork, not individual method invocations."
        ]
        if not alloc_collected:
            warnings.append("Allocation metric not collected (run JMH with `-prof gc` to enable).")

        metadata: dict[str, Any] = {
            "tool": "jmh",
            "benchmark": first.get("benchmark"),
            "mode": mode,
            "direction": direction,
            "unit": unit,
            "forks": first.get("forks"),
            "warmup_iterations": first.get("warmupIterations"),
            "measurement_iterations": first.get("measurementIterations"),
            "jdk_version": first.get("jdkVersion"),
            "vm_name": first.get("vmName"),
            "vm_version": first.get("vmVersion"),
            "jvm_args": first.get("jvmArgs", []),
            "allocation_collected": alloc_collected,
            "real_tool_verified": False,
        }
        return ParsedAdapterOutput(metrics=metrics, metadata=metadata, warnings=warnings)
