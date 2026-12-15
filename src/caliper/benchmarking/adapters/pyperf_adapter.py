"""pyperf adapter (master §6 item 4)."""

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


class PyperfAdapter(BenchmarkAdapter):
    name = "pyperf"
    category_support = "native"
    required_tools = ("pyperf",)
    sampling_honor_mode = "exact"
    warmup_note = "pyperf --warmups mapped directly; run 0 calibration skipped"
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        if importlib.util.find_spec("pyperf") is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.MISSING_DEPENDENCY,
                reason="pyperf is not installed in the active Python environment",
            )
        try:
            ver = importlib.metadata.version("pyperf")
        except importlib.metadata.PackageNotFoundError:
            ver = "unknown"
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            version=ver,
            reason=f"pyperf available via {sys.executable}",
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
        out_json = artifact_dir / "pyperf.json"
        values = max(1, plan.measurement_iterations.value)
        warmups = max(0, plan.warmup_iterations.value)
        argv = [
            *definition.command,
            "--processes=1",
            f"--values={values}",
            f"--warmups={warmups}",
            f"--output={out_json}",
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
        data = json.loads(output_files["json"].read_text(encoding="utf-8"))
        benchmarks = data.get("benchmarks", [])
        if not benchmarks:
            return ParsedAdapterOutput(metrics={}, warnings=["pyperf JSON contained no benchmarks"])
        samples_ms: list[float] = []
        warmups_ms: list[float] = []
        for run in benchmarks[0].get("runs", []):
            # Run 0 is calibration (no 'values' key)
            for w in run.get("warmups", []):
                if isinstance(w, list) and len(w) >= 2:
                    warmups_ms.append(float(w[1]) * 1000.0)
            for v in run.get("values", []):
                samples_ms.append(float(v) * 1000.0)
        return ParsedAdapterOutput(
            metrics={
                "duration_ms": MetricSeries(
                    unit="ms",
                    samples=samples_ms,
                    warmup_samples=warmups_ms,
                    clock="pyperf_perf_counter",
                )
            },
            metadata={"pyperf_metadata": benchmarks[0].get("metadata", {})},
        )
