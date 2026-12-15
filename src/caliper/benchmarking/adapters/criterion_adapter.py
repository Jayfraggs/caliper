"""Rust / Criterion adapter (master §6 item 5)."""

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


class CriterionAdapter(BenchmarkAdapter):
    name = "criterion"
    category_support = "native"
    required_tools = ("cargo",)
    sampling_honor_mode = "minimum"
    warmup_note = "Criterion uses time-based warmup; --sample-size >= 10"
    real_tool_verified = False

    def detect(self) -> CapabilityResult:
        exe = find_executable("cargo")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.UNAVAILABLE,
                reason="cargo executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="benchmark",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found cargo at {exe}",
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
        crit_home = artifact_dir / "criterion_home"
        sample_size = max(10, plan.measurement_iterations.value)
        argv = list(definition.command)
        if "--" not in argv:
            argv.append("--")
        argv.extend(["--sample-size", str(sample_size)])

        env = dict(definition.env)
        env["CRITERION_HOME"] = str(crit_home)
        return AdapterInvocation(
            argv=tuple(argv),
            env=env,
            output_files={"criterion_home": crit_home},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedAdapterOutput:
        _ = (stdout, stderr)
        crit_home = output_files["criterion_home"]
        sample_files = sorted(crit_home.rglob("new/sample.json")) if crit_home.is_dir() else []
        if not sample_files:
            return ParsedAdapterOutput(
                metrics={},
                warnings=[f"No Criterion new/sample.json found under {crit_home}"],
            )

        sample_path = sample_files[0]
        data = json.loads(sample_path.read_text(encoding="utf-8"))
        iters = data.get("iters", [])
        times_ns = data.get("times", [])
        samples_ms: list[float] = []
        for it, tm in zip(iters, times_ns, strict=False):
            it_f = float(it)
            if it_f > 0:
                samples_ms.append((float(tm) / it_f) / 1_000_000.0)

        bench_id: str | None = None
        bench_json = sample_path.parent / "benchmark.json"
        if bench_json.is_file():
            bdata = json.loads(bench_json.read_text(encoding="utf-8"))
            bench_id = bdata.get("full_id") or bdata.get("function_id")

        return ParsedAdapterOutput(
            metrics={
                "duration_ms": MetricSeries(
                    unit="ms", samples=samples_ms, clock="criterion_ns_per_iter"
                )
            },
            metadata={"criterion_benchmark_id": bench_id, "sample_file": str(sample_path)},
        )
