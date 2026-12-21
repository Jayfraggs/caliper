"""Profiler adapters subpackage."""

from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.adapters.cprofile_adapter import CProfileAdapter
from caliper.profiling.adapters.dotnet_trace_adapter import DotnetTraceAdapter
from caliper.profiling.adapters.generic_adapter import GenericProfilerAdapter
from caliper.profiling.adapters.jfr_adapter import JfrAdapter
from caliper.profiling.adapters.memray_adapter import MemrayAdapter
from caliper.profiling.adapters.node_cpuprof_adapter import NodeCpuProfAdapter
from caliper.profiling.adapters.node_heap_prof_adapter import NodeHeapProfAdapter
from caliper.profiling.adapters.perf_adapter import (
    CargoFlamegraphAdapter,
    PerfAdapter,
    SamplyAdapter,
    parse_folded_stacks,
)
from caliper.profiling.adapters.pyspy_adapter import PySpyAdapter
from caliper.profiling.adapters.registry import DEFERRED_PROFILERS, ProfilerRegistry
from caliper.profiling.adapters.scalene_adapter import ScaleneAdapter
from caliper.profiling.adapters.speedscope import parse_speedscope_json
from caliper.profiling.adapters.tracemalloc_adapter import TracemallocAdapter

__all__ = [
    "CProfileAdapter",
    "CargoFlamegraphAdapter",
    "DEFERRED_PROFILERS",
    "DotnetTraceAdapter",
    "GenericProfilerAdapter",
    "JfrAdapter",
    "MemrayAdapter",
    "NodeCpuProfAdapter",
    "NodeHeapProfAdapter",
    "ParsedProfileOutput",
    "PerfAdapter",
    "ProfilerAdapter",
    "ProfilerInvocation",
    "ProfilerRegistry",
    "PySpyAdapter",
    "SamplyAdapter",
    "ScaleneAdapter",
    "TracemallocAdapter",
    "parse_folded_stacks",
    "parse_speedscope_json",
]
