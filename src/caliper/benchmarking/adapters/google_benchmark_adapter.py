"""Google Benchmark JSON report adapter (L3, fixture-tested)."""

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
from caliper.models import CapabilityResult, CapabilityStatus


class GoogleBenchmarkAdapter(BenchmarkAdapter):
    """Adapter for Google Benchmark binaries emitting `--benchmark_format=json`."""

    name = "google-benchmark"
    category_support = "native"
    required_tools = ()
    sampling_honor_mode = "exact"
    warmup_note = (
        "Uses `--benchmark_repetitions=N` and `--benchmark_report_aggregates_only=false`. "
        "Warmup is controlled via `--benchmark_min_warmup_time` depending on library version."
    )
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=(
                "Google Benchmark parser is built in (requires a user-built benchmark binary; "
                "fixture-tested, real tool NOT RUN)."
            ),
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
        out_json = artifact_dir / "gbench.json"
        reps = max(1, plan.measurement_iterations.value)
        argv = [
            *definition.command,
            "--benchmark_format=json",
            f"--benchmark_out={out_json}",
            f"--benchmark_repetitions={reps}",
            "--benchmark_report_aggregates_only=false",
        ]
        return AdapterInvocation(argv=tuple(argv), output_files={"gbench_json": out_json})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = stderr
        out_path = output_files.get("gbench_json")
        raw_text = (
            out_path.read_text(encoding="utf-8")
            if out_path is not None and out_path.exists()
            else stdout
        )
        data: dict[str, Any] = json.loads(raw_text)
        ctx: dict[str, Any] = data.get("context", {})
        entries: list[dict[str, Any]] = data.get("benchmarks", [])

        real_times: list[float] = []
        cpu_times: list[float] = []
        aggregates: list[dict[str, Any]] = []
        time_unit = "ns"

        for entry in entries:
            run_type = entry.get("run_type", "iteration")
            if run_type == "aggregate":
                aggregates.append(
                    {
                        "name": entry.get("name"),
                        "aggregate_name": entry.get("aggregate_name"),
                        "real_time": entry.get("real_time"),
                        "cpu_time": entry.get("cpu_time"),
                    }
                )
                continue
            time_unit = str(entry.get("time_unit", time_unit))
            if entry.get("real_time") is not None:
                real_times.append(float(entry["real_time"]))
            if entry.get("cpu_time") is not None:
                cpu_times.append(float(entry["cpu_time"]))

        if not real_times and not cpu_times:
            raise ValueError("No Google Benchmark iteration entries found in JSON.")

        metrics: dict[str, MetricSeries] = {}
        if real_times:
            metrics["real_time"] = MetricSeries(
                unit=time_unit, samples=real_times, clock="gbench_real_time"
            )
        if cpu_times:
            metrics["cpu_time"] = MetricSeries(
                unit=time_unit, samples=cpu_times, clock="gbench_cpu_time"
            )

        warnings: list[str] = []
        build_type = str(ctx.get("library_build_type", "")).lower()
        blocking_flags: list[str] = []
        if build_type == "debug":
            msg = "BLOCKING: benchmark built without optimisation (library_build_type=debug)."
            warnings.append(msg)
            blocking_flags.append("debug_build")
        if ctx.get("cpu_scaling_enabled") is True:
            warnings.append(
                "WARNING: CPU frequency scaling is enabled; timing noise may be elevated."
            )

        metadata: dict[str, Any] = {
            "tool": "google-benchmark",
            "library_build_type": ctx.get("library_build_type"),
            "cpu_scaling_enabled": ctx.get("cpu_scaling_enabled"),
            "load_avg": ctx.get("load_avg"),
            "blocking_flags": blocking_flags,
            "aggregate_count": len(aggregates),
            "aggregates": aggregates,
            "real_tool_verified": False,
        }
        return ParsedAdapterOutput(metrics=metrics, metadata=metadata, warnings=warnings)
