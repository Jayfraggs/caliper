"""Benchmark adapter registry including deferred D-09 placeholders."""

from __future__ import annotations

from caliper.benchmarking.adapters.base import BenchmarkAdapter
from caliper.benchmarking.adapters.benchmarkdotnet_adapter import BenchmarkDotNetAdapter
from caliper.benchmarking.adapters.benchmarkjs_adapter import BenchmarkJsAdapter
from caliper.benchmarking.adapters.criterion_adapter import CriterionAdapter
from caliper.benchmarking.adapters.generic import GenericAdapter, NodeProtocolAdapter
from caliper.benchmarking.adapters.go_bench_adapter import GoTestBenchAdapter
from caliper.benchmarking.adapters.google_benchmark_adapter import GoogleBenchmarkAdapter
from caliper.benchmarking.adapters.jmh_adapter import JmhAdapter
from caliper.benchmarking.adapters.load_adapters import (
    AutocannonAdapter,
    K6Adapter,
    LocustAdapter,
)
from caliper.benchmarking.adapters.pyperf_adapter import PyperfAdapter
from caliper.benchmarking.adapters.pytest_bench import PytestBenchmarkAdapter
from caliper.benchmarking.size_adapter import SizeAdapter
from caliper.models import CapabilityResult, CapabilityStatus

DEFERRED_ADAPTERS: dict[str, str] = {}


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, BenchmarkAdapter] = {}
        for ad in (
            GenericAdapter(),
            NodeProtocolAdapter(),
            PytestBenchmarkAdapter(),
            PyperfAdapter(),
            CriterionAdapter(),
            BenchmarkJsAdapter(),
            JmhAdapter(),
            BenchmarkDotNetAdapter(),
            GoTestBenchAdapter(),
            GoogleBenchmarkAdapter(),
            AutocannonAdapter(),
            K6Adapter(),
            LocustAdapter(),
            SizeAdapter(),
        ):
            self._adapters[ad.name] = ad

    def get(self, name: str) -> BenchmarkAdapter:
        if name not in self._adapters:
            raise KeyError(f"Unknown benchmark adapter: {name}")
        return self._adapters[name]

    def list_adapters(self) -> list[BenchmarkAdapter]:
        return [self._adapters[k] for k in sorted(self._adapters)]

    def capability_summary(self) -> list[CapabilityResult]:
        out = [ad.detect() for ad in self.list_adapters()]
        for name in sorted(DEFERRED_ADAPTERS):
            out.append(
                CapabilityResult(
                    name=name,
                    category="benchmark",
                    status=CapabilityStatus.UNAVAILABLE,
                    reason=DEFERRED_ADAPTERS[name],
                    detail={"implemented": False, "real_tool_verified": False},
                )
            )
        return out
