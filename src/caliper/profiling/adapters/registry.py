"""Profiler adapter registry including documented-not-implemented placeholders."""

from __future__ import annotations

from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import ProfilerAdapter
from caliper.profiling.adapters.cprofile_adapter import CProfileAdapter
from caliper.profiling.adapters.dotnet_trace_adapter import DotnetTraceAdapter
from caliper.profiling.adapters.generic_adapter import GenericProfilerAdapter
from caliper.profiling.adapters.go_pprof_adapter import GoPprofAdapter
from caliper.profiling.adapters.jfr_adapter import JfrAdapter
from caliper.profiling.adapters.memray_adapter import MemrayAdapter
from caliper.profiling.adapters.node_cpuprof_adapter import NodeCpuProfAdapter
from caliper.profiling.adapters.node_heap_prof_adapter import NodeHeapProfAdapter
from caliper.profiling.adapters.perf_adapter import (
    CargoFlamegraphAdapter,
    PerfAdapter,
    SamplyAdapter,
)
from caliper.profiling.adapters.pyspy_adapter import PySpyAdapter
from caliper.profiling.adapters.scalene_adapter import ScaleneAdapter
from caliper.profiling.adapters.tracemalloc_adapter import TracemallocAdapter
from caliper.profiling.adapters.valgrind_adapter import ValgrindCallgrindAdapter

DEFERRED_PROFILERS: dict[str, str] = {
    "nsight": "NVIDIA Nsight Systems/Compute adapter is documented, not implemented",
}


class ProfilerRegistry:
    def __init__(self) -> None:
        self._adapters: dict[str, ProfilerAdapter] = {}
        for ad in (
            CProfileAdapter(),
            TracemallocAdapter(),
            PySpyAdapter(),
            ScaleneAdapter(),
            MemrayAdapter(),
            JfrAdapter(),
            DotnetTraceAdapter(),
            GoPprofAdapter(),
            ValgrindCallgrindAdapter(),
            PerfAdapter(),
            CargoFlamegraphAdapter(),
            SamplyAdapter(),
            NodeCpuProfAdapter(),
            NodeHeapProfAdapter(),
            GenericProfilerAdapter(),
        ):
            self._adapters[ad.name] = ad

    def get(self, name: str) -> ProfilerAdapter:
        if name not in self._adapters:
            raise KeyError(f"Unknown profiler adapter: {name}")
        return self._adapters[name]

    def list_adapters(self) -> list[ProfilerAdapter]:
        return [self._adapters[k] for k in sorted(self._adapters)]

    def capability_summary(self) -> list[CapabilityResult]:
        out = [ad.detect() for ad in self.list_adapters()]
        for name in sorted(DEFERRED_PROFILERS):
            out.append(
                CapabilityResult(
                    name=name,
                    category="profiler",
                    status=CapabilityStatus.UNAVAILABLE,
                    reason=DEFERRED_PROFILERS[name],
                    detail={"implemented": False, "real_tool_verified": False},
                )
            )
        return out
