"""Integration capability registry (L3)."""

from __future__ import annotations

from collections.abc import Callable

from caliper.models import CapabilityResult, CapabilityStatus

ProbeFn = Callable[[], CapabilityResult]


class CapabilityRegistry:
    """Registry of integration probes for doctor and integrations commands."""

    def __init__(self) -> None:
        self._probes: dict[str, ProbeFn] = {}

    def register(self, name: str, probe: ProbeFn) -> None:
        self._probes[name] = probe

    def check_all(self) -> list[CapabilityResult]:
        results: list[CapabilityResult] = []
        for name in sorted(self._probes):
            try:
                results.append(self._probes[name]())
            except Exception as exc:  # pragma: no cover - defensive boundary
                results.append(
                    CapabilityResult(
                        name=name,
                        category="integration",
                        status=CapabilityStatus.EXECUTION_FAILED,
                        reason=f"Probe raised {type(exc).__name__}: {exc}",
                    )
                )
        return results
