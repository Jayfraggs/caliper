"""Generic and Node-protocol benchmark adapters."""

from __future__ import annotations

import json
from pathlib import Path

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus


def parse_caliper_protocol_jsonl(stdout: str) -> ParsedAdapterOutput | None:
    """Parse optional `caliper_protocol: 1` JSON-lines from stdout."""
    saw_header = False
    metrics: dict[str, MetricSeries] = {}
    for line in stdout.splitlines():
        s = line.strip()
        if not s.startswith("{"):
            continue
        try:
            obj = json.loads(s)
        except json.JSONDecodeError:
            continue
        if not isinstance(obj, dict):
            continue
        if obj.get("caliper_protocol") == 1:
            saw_header = True
            if "metric" in obj and isinstance(obj.get("samples"), list):
                name = str(obj["metric"])
                unit = str(obj.get("unit", "ms"))
                series = metrics.setdefault(
                    name,
                    MetricSeries(
                        unit=unit, samples=[], warmup_samples=[], clock="caliper_protocol_1"
                    ),
                )
                for raw_val in obj["samples"]:
                    series.samples.append(float(raw_val))
            continue
        if saw_header and "metric" in obj and "value" in obj:
            name = str(obj["metric"])
            unit = str(obj.get("unit", "ms"))
            val = float(obj["value"])
            is_warmup = bool(obj.get("warmup", False))
            series = metrics.setdefault(
                name,
                MetricSeries(unit=unit, samples=[], warmup_samples=[], clock="caliper_protocol_1"),
            )
            if is_warmup:
                series.warmup_samples.append(val)
            else:
                series.samples.append(val)
    if not saw_header:
        return None
    return ParsedAdapterOutput(metrics=metrics, metadata={"protocol": 1})


class GenericAdapter(BenchmarkAdapter):
    name = "generic"
    category_support = "custom"
    sampling_honor_mode = "exact"
    warmup_note = "includes process startup per repetition unless caliper_protocol: 1 is emitted"
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason="Built-in generic command runner is always available",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = (work_dir, artifact_dir)
        return AdapterInvocation(
            argv=tuple(definition.command),
            env=dict(definition.env),
            repeats=plan.measurement_iterations.value,
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = (stderr, output_files)
        proto = parse_caliper_protocol_jsonl(stdout)
        if proto is not None:
            return proto
        return ParsedAdapterOutput(metrics={})


class NodeProtocolAdapter(GenericAdapter):
    name = "node-protocol"
    required_tools = ("node",)
    warmup_note = "Node self-timed via performance.now() using caliper_protocol: 1"
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("node")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="node executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found node at {exe}",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = (work_dir, artifact_dir)
        env = dict(definition.env)
        env["CALIPER_WARMUP"] = str(plan.warmup_iterations.value)
        env["CALIPER_ITERATIONS"] = str(plan.measurement_iterations.value)
        return AdapterInvocation(argv=tuple(definition.command), env=env, repeats=1)
