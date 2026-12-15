"""pytest-benchmark adapter (master §6 item 3)."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import sys
from pathlib import Path

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
from caliper.models import CapabilityResult, CapabilityStatus


class PytestBenchmarkAdapter(BenchmarkAdapter):
    name = "pytest-benchmark"
    category_support = "native"
    required_tools = ("pytest", "pytest-benchmark")
    sampling_honor_mode = "minimum"
    warmup_note = "pytest-benchmark controls warmup internally"
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        if importlib.util.find_spec("pytest") is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.MISSING_DEPENDENCY,
                reason="pytest is not installed in the active Python environment",
            )
        if importlib.util.find_spec("pytest_benchmark") is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.MISSING_DEPENDENCY,
                reason="pytest-benchmark is not installed in the active Python environment",
            )
        try:
            ver = importlib.metadata.version("pytest-benchmark")
        except importlib.metadata.PackageNotFoundError:
            ver = "unknown"
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            version=ver,
            reason=f"pytest-benchmark available via {sys.executable}",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = work_dir
        out_json = artifact_dir / "pytest_benchmark.json"
        rounds = max(1, plan.measurement_iterations.value)
        argv = [
            *definition.command,
            f"--benchmark-min-rounds={rounds}",
            "--benchmark-max-time=0.000001",
            "--benchmark-save-data",
            f"--benchmark-json={out_json}",
        ]
        return AdapterInvocation(
            argv=tuple(argv),
            env=dict(definition.env),
            output_files={"json": out_json},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = (stdout, stderr)
        json_path = output_files["json"]
        data = json.loads(json_path.read_text(encoding="utf-8"))
        benchmarks = data.get("benchmarks", [])
        if not benchmarks:
            return ParsedAdapterOutput(
                metrics={},
                warnings=["pytest-benchmark JSON contained no benchmarks"],
            )
        first = benchmarks[0]
        raw_secs = first.get("stats", {}).get("data", [])
        samples_ms = [float(s) * 1000.0 for s in raw_secs]
        return ParsedAdapterOutput(
            metrics={
                "duration_ms": MetricSeries(
                    unit="ms", samples=samples_ms, clock="pytest_benchmark_timer"
                )
            },
            metadata={
                "benchmark_fullname": first.get("fullname"),
                "machine_info": data.get("machine_info", {}),
                "rounds_collected": len(samples_ms),
            },
        )
