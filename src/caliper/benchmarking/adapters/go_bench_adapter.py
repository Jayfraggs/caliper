"""Go `go test -bench` benchmark adapter (L3, live-verified on Go 1.24)."""

from __future__ import annotations

import json
import re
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

_BENCH_LINE_RE = re.compile(
    r"^(Benchmark\S+)\s+(\d+)\s+([0-9.]+)\s+ns/op"
    r"(?:\s+([0-9.]+)\s+B/op)?"
    r"(?:\s+([0-9.]+)\s+allocs/op)?"
)


class GoTestBenchAdapter(BenchmarkAdapter):
    """Adapter for `go test -run ^$ -bench . -benchmem -count N -json`."""

    name = "go-test-bench"
    category_support = "native"
    required_tools = ("go",)
    sampling_honor_mode = "exact"
    warmup_note = (
        "Go `testing.B` chooses `b.N` and calibrates internally; explicit warmup "
        "iterations are unsupported. Each `-count` repetition produces one sample."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("go")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="go executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found go at {exe}.",
            detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        definition: BenchmarkDefinition,
        plan: SamplingPlan,
        work_dir: Path,
        artifact_dir: Path,
    ) -> AdapterInvocation:
        _ = (work_dir, artifact_dir)
        count = max(1, plan.measurement_iterations.value)
        argv = [
            "go",
            "test",
            "-run",
            "^$",
            "-bench",
            ".",
            "-benchmem",
            "-count",
            str(count),
            "-json",
            *(definition.command[1:] if definition.command[0] == "go" else definition.command),
        ]
        return AdapterInvocation(argv=tuple(argv))

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = (stderr, output_files)
        chunks: list[str] = []
        for raw_line in stdout.splitlines():
            stripped = raw_line.strip()
            if not stripped:
                continue
            if stripped.startswith("{"):
                try:
                    ev: dict[str, Any] = json.loads(stripped)
                except json.JSONDecodeError:
                    chunks.append(raw_line + "\n")
                    continue
                if ev.get("Action") == "output" and isinstance(ev.get("Output"), str):
                    chunks.append(ev["Output"])
            else:
                chunks.append(raw_line + "\n")

        text_lines = [line.strip() for line in "".join(chunks).splitlines() if line.strip()]

        ns_samples: list[float] = []
        bytes_samples: list[float] = []
        allocs_samples: list[float] = []
        bench_names: list[str] = []

        for line in text_lines:
            m = _BENCH_LINE_RE.match(line)
            if not m:
                continue
            bench_names.append(m.group(1))
            ns_samples.append(float(m.group(3)))
            if m.group(4) is not None:
                bytes_samples.append(float(m.group(4)))
            if m.group(5) is not None:
                allocs_samples.append(float(m.group(5)))

        if not ns_samples:
            raise ValueError("No Go benchmark result lines found in output.")

        metrics: dict[str, MetricSeries] = {
            "ns_op": MetricSeries(unit="ns/op", samples=ns_samples, clock="go_test_bench"),
        }
        if bytes_samples:
            metrics["bytes_per_op"] = MetricSeries(
                unit="B/op", samples=bytes_samples, clock="go_benchmem"
            )
        if allocs_samples:
            metrics["allocs_per_op"] = MetricSeries(
                unit="allocs/op", samples=allocs_samples, clock="go_benchmem"
            )

        return ParsedAdapterOutput(
            metrics=metrics,
            metadata={
                "tool": "go-test-bench",
                "benchmarks": sorted(set(bench_names)),
                "repetitions": len(ns_samples),
                "allocation_collected": bool(bytes_samples or allocs_samples),
                "real_tool_verified": self.real_tool_verified,
            },
            warnings=[
                "Each `-count` repetition is one sample; Go calibrates `b.N` internally "
                "(no per-iteration raw series)."
            ],
        )
