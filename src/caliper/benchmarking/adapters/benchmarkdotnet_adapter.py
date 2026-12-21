"""BenchmarkDotNet JSON report adapter (L2, fixture-tested)."""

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


class BenchmarkDotNetAdapter(BenchmarkAdapter):
    """Adapter for BenchmarkDotNet full JSON reports (`--exporters json`)."""

    name = "benchmarkdotnet"
    category_support = "native"
    required_tools = ("dotnet",)
    sampling_honor_mode = "exact"
    warmup_note = (
        "Only Workload/Actual measurements are used as raw samples; Pilot, Warmup, and "
        "Overhead stages are excluded from sample statistics."
    )
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        exe = find_executable("dotnet")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="dotnet executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": False},
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found dotnet at {exe} (BenchmarkDotNet not live-verified in this VM).",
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
        artifacts = artifact_dir / "bdn"
        argv = [
            *definition.command,
            "-c",
            "Release",
            "--",
            "--exporters",
            "json",
            "--artifacts",
            str(artifacts),
            "--warmupCount",
            str(plan.warmup_iterations.value),
            "--iterationCount",
            str(plan.measurement_iterations.value),
        ]
        return AdapterInvocation(argv=tuple(argv), output_files={"artifacts_dir": artifacts})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        combined = f"{stdout}\n{stderr}"
        if "non-optimized" in combined.lower() or "debug configuration" in combined.lower():
            raise ValueError("BenchmarkDotNet refused an unoptimised build; run with `-c Release`.")

        artifacts_dir = output_files.get("artifacts_dir")
        raw_text = ""
        if artifacts_dir is not None and artifacts_dir.is_dir():
            reports = sorted((artifacts_dir / "results").glob("*-report-full.json"))
            if not reports:
                reports = sorted(artifacts_dir.rglob("*.json"))
            if reports:
                raw_text = reports[0].read_text(encoding="utf-8")
        if not raw_text:
            raw_text = stdout

        data: dict[str, Any] = json.loads(raw_text)
        benchmarks = data.get("Benchmarks", [])
        if not benchmarks:
            raise ValueError("BenchmarkDotNet JSON report contains no Benchmarks entries.")

        first = benchmarks[0]
        measurements = first.get("Measurements", [])
        actual_ns: list[float] = []
        warmup_ns: list[float] = []
        excluded_counts: dict[str, int] = {}

        for m in measurements:
            stage = str(m.get("IterationStage", ""))
            mode = str(m.get("IterationMode", ""))
            ops = float(m.get("Operations", 1) or 1)
            nanos = float(m.get("Nanoseconds", 0.0) or 0.0)
            per_op = nanos / ops if ops > 0 else nanos
            if mode == "Workload" and stage == "Actual":
                actual_ns.append(per_op)
            else:
                key = f"{mode}/{stage}"
                excluded_counts[key] = excluded_counts.get(key, 0) + 1
                if stage == "Warmup":
                    warmup_ns.append(per_op)

        metrics: dict[str, MetricSeries] = {
            "duration_ns_per_op": MetricSeries(
                unit="ns/op",
                samples=actual_ns,
                warmup_samples=warmup_ns,
                clock="bdn_workload_actual",
            )
        }

        memory = first.get("Memory")
        mem_collected = False
        if isinstance(memory, dict):
            bpo = memory.get("BytesAllocatedPerOperation")
            if bpo is not None:
                metrics["allocation_bytes_per_op"] = MetricSeries(
                    unit="B/op",
                    samples=[float(bpo)],
                    clock="bdn_memory_diagnoser",
                )
                mem_collected = True
            for gen_key in ("Gen0Collections", "Gen1Collections", "Gen2Collections"):
                if memory.get(gen_key) is not None:
                    metrics[gen_key.lower()] = MetricSeries(
                        unit="count",
                        samples=[float(memory[gen_key])],
                        clock="bdn_memory_diagnoser",
                    )

        host = data.get("HostEnvironmentInfo", {})
        metadata: dict[str, Any] = {
            "tool": "benchmarkdotnet",
            "title": data.get("Title"),
            "benchmark": first.get("FullName"),
            "excluded_measurement_counts": excluded_counts,
            "runtime_version": host.get("RuntimeVersion"),
            "dotnet_cli_version": host.get("DotNetCliVersion"),
            "memory_diagnoser_collected": mem_collected,
            "real_tool_verified": False,
        }
        return ParsedAdapterOutput(
            metrics=metrics,
            metadata=metadata,
            warnings=[
                "Only Workload/Actual measurements are included as raw samples "
                "(Pilot/Warmup/Overhead excluded)."
            ],
        )
