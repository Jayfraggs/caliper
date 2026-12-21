"""Benchmark adapters subpackage."""

from caliper.benchmarking.adapters.base import (
    AdapterInvocation,
    BenchmarkAdapter,
    MetricSeries,
    ParsedAdapterOutput,
)
from caliper.benchmarking.adapters.benchmarkdotnet_adapter import BenchmarkDotNetAdapter
from caliper.benchmarking.adapters.benchmarkjs_adapter import (
    BenchmarkJsAdapter,
    format_node_options_with_hook,
)
from caliper.benchmarking.adapters.criterion_adapter import CriterionAdapter
from caliper.benchmarking.adapters.generic import (
    GenericAdapter,
    NodeProtocolAdapter,
    parse_caliper_protocol_jsonl,
)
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
from caliper.benchmarking.adapters.registry import DEFERRED_ADAPTERS, AdapterRegistry

__all__ = [
    "AdapterInvocation",
    "AdapterRegistry",
    "AutocannonAdapter",
    "BenchmarkAdapter",
    "BenchmarkDotNetAdapter",
    "BenchmarkJsAdapter",
    "CriterionAdapter",
    "DEFERRED_ADAPTERS",
    "GenericAdapter",
    "GoTestBenchAdapter",
    "GoogleBenchmarkAdapter",
    "JmhAdapter",
    "K6Adapter",
    "LocustAdapter",
    "MetricSeries",
    "NodeProtocolAdapter",
    "ParsedAdapterOutput",
    "PyperfAdapter",
    "PytestBenchmarkAdapter",
    "format_node_options_with_hook",
    "parse_caliper_protocol_jsonl",
]
