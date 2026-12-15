"""Detection-level integration capability probes (L2, P2)."""

from __future__ import annotations

import importlib.util
import shutil
import sys

from caliper.integrations.registry import CapabilityRegistry
from caliper.models import CapabilityResult, CapabilityStatus


def _probe_python_pkg(name: str, category: str) -> CapabilityResult:
    if importlib.util.find_spec(name.replace("-", "_")) is not None:
        return CapabilityResult(
            name=name,
            category=category,
            status=CapabilityStatus.AVAILABLE,
            reason=f"Python module {name} is importable in current environment",
            detail={"platforms": ["linux", "macos", "windows"], "implemented_in": "P4/P5"},
        )
    return CapabilityResult(
        name=name,
        category=category,
        status=CapabilityStatus.MISSING_DEPENDENCY,
        reason=f"Python package {name} is not installed in current environment",
        detail={"platforms": ["linux", "macos", "windows"], "implemented_in": "P4/P5"},
    )


def _probe_binary(
    name: str,
    exe: str,
    category: str,
    *,
    linux_only: bool = False,
    implemented_in: str = "P4/P5",
) -> CapabilityResult:
    platforms = ["linux"] if linux_only else ["linux", "macos", "windows"]
    if linux_only and not sys.platform.startswith("linux"):
        return CapabilityResult(
            name=name,
            category=category,
            status=CapabilityStatus.UNSUPPORTED_PLATFORM,
            reason=f"{name} is only supported on Linux",
            detail={"platforms": platforms, "implemented_in": implemented_in},
        )
    found = shutil.which(exe)
    if found:
        return CapabilityResult(
            name=name,
            category=category,
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found {exe} at {found}",
            detail={"platforms": platforms, "implemented_in": implemented_in},
        )
    return CapabilityResult(
        name=name,
        category=category,
        status=CapabilityStatus.UNAVAILABLE,
        reason=f"{exe} not found on PATH",
        detail={"platforms": platforms, "implemented_in": implemented_in},
    )


def register_detection_capabilities(registry: CapabilityRegistry) -> CapabilityRegistry:
    """Register detection-level profiler and benchmark integrations (no execution)."""
    registry.register(
        "cprofile",
        lambda: CapabilityResult(
            name="cprofile",
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason="Python stdlib cProfile is always available",
            detail={"platforms": ["linux", "macos", "windows"], "implemented_in": "P5"},
        ),
    )
    registry.register(
        "pytest-benchmark", lambda: _probe_python_pkg("pytest-benchmark", "benchmark")
    )
    registry.register("pyperf", lambda: _probe_python_pkg("pyperf", "benchmark"))
    registry.register(
        "py-spy", lambda: _probe_binary("py-spy", "py-spy", "profiler", implemented_in="P5")
    )
    registry.register(
        "perf",
        lambda: _probe_binary("perf", "perf", "profiler", linux_only=True, implemented_in="P5"),
    )
    registry.register(
        "criterion", lambda: _probe_binary("criterion", "cargo", "benchmark", implemented_in="P4")
    )
    registry.register(
        "benchmark.js",
        lambda: _probe_binary("benchmark.js", "node", "benchmark", implemented_in="P4"),
    )
    registry.register(
        "go-test-bench",
        lambda: _probe_binary("go-test-bench", "go", "benchmark", implemented_in="deferred (D-09)"),
    )
    registry.register(
        "jmh", lambda: _probe_binary("jmh", "java", "benchmark", implemented_in="deferred (D-09)")
    )
    registry.register(
        "benchmarkdotnet",
        lambda: _probe_binary(
            "benchmarkdotnet", "dotnet", "benchmark", implemented_in="deferred (D-09)"
        ),
    )
    return registry
