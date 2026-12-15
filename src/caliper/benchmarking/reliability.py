"""Reliability and validation flag evaluation (no sample is ever removed)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from caliper.benchmarking.models import BenchmarkStatus, MetricSummary, ReliabilityFlag
from caliper.benchmarking.statistics import detect_trend_drift, detect_warmup_instability


@dataclass(frozen=True)
class ReliabilityContext:
    minimum_samples: int = 20
    cv_threshold: float = 0.25
    run_status: BenchmarkStatus = BenchmarkStatus.COMPLETED
    warmup_samples: Sequence[float] | None = None
    load_before: float | None = None
    load_after: float | None = None
    load_observable: bool = True
    thermal_power_unstable: bool | None = None
    cpu_freq_changed: bool | None = None
    tool_versions_before: dict[str, str] | None = None
    tool_versions_after: dict[str, str] | None = None


def evaluate_reliability(
    samples: Sequence[float],
    summary: MetricSummary,
    ctx: ReliabilityContext,
) -> list[ReliabilityFlag]:
    """Evaluate reliability flags for a sample series without altering samples."""
    flags: list[ReliabilityFlag] = []
    n = len(samples)

    if ctx.run_status != BenchmarkStatus.COMPLETED:
        flags.append(
            ReliabilityFlag(
                code="incomplete_run",
                severity="blocking",
                message=f"Run did not complete normally (status={ctx.run_status.value}).",
                evidence={"status": ctx.run_status.value},
            )
        )

    if n < ctx.minimum_samples:
        flags.append(
            ReliabilityFlag(
                code="insufficient_repetitions",
                severity="blocking",
                message=f"Collected {n} samples; minimum required is {ctx.minimum_samples}.",
                evidence={"count": n, "minimum_samples": ctx.minimum_samples},
            )
        )

    if summary.cv is not None and summary.cv > ctx.cv_threshold:
        flags.append(
            ReliabilityFlag(
                code="high_variance",
                severity="warning",
                message=(
                    f"Coefficient of variation {summary.cv:.3f} exceeds {ctx.cv_threshold:.3f}."
                ),
                evidence={"cv": summary.cv, "threshold": ctx.cv_threshold},
            )
        )

    warmup_bad, rel_shift = detect_warmup_instability(samples, ctx.warmup_samples)
    if warmup_bad:
        flags.append(
            ReliabilityFlag(
                code="warmup_instability",
                severity="warning",
                message=f"Warmup/early samples differ from steady state by {rel_shift:.1%}.",
                evidence={"relative_shift": rel_shift},
            )
        )

    if summary.outlier_indices:
        flags.append(
            ReliabilityFlag(
                code="outliers_detected",
                severity="info",
                message=(
                    f"Detected {len(summary.outlier_indices)} outlier(s) "
                    f"via {summary.outlier_method}; all samples retained."
                ),
                evidence={
                    "indices": summary.outlier_indices,
                    "method": summary.outlier_method,
                },
            )
        )

    drift_bad, rho, t_stat = detect_trend_drift(samples)
    if drift_bad:
        flags.append(
            ReliabilityFlag(
                code="trend_drift",
                severity="warning",
                message=f"Monotone drift detected across iteration order (rho={rho:.3f}).",
                evidence={"spearman_rho": rho, "t_stat": t_stat},
            )
        )

    if ctx.cpu_freq_changed is True:
        flags.append(
            ReliabilityFlag(
                code="environment_changed_during_run",
                severity="warning",
                message="CPU frequency changed between start and end of run.",
                evidence={"cpu_freq_changed": True},
            )
        )

    if (
        ctx.tool_versions_before is not None
        and ctx.tool_versions_after is not None
        and ctx.tool_versions_before != ctx.tool_versions_after
    ):
        flags.append(
            ReliabilityFlag(
                code="tool_version_changed",
                severity="warning",
                message="Tool version changed relative to reference.",
                evidence={
                    "before": ctx.tool_versions_before,
                    "after": ctx.tool_versions_after,
                },
            )
        )

    if not ctx.load_observable:
        flags.append(
            ReliabilityFlag(
                code="cpu_contention_not_observable",
                severity="info",
                message="CPU load average is not observable on this platform.",
                evidence={"observable": False},
            )
        )
    elif (
        ctx.load_before is not None
        and ctx.load_after is not None
        and ctx.load_after > max(1.0, ctx.load_before * 1.5 + 0.5)
    ):
        flags.append(
            ReliabilityFlag(
                code="cpu_contention",
                severity="warning",
                message=(
                    f"System load rose during run ({ctx.load_before:.2f} -> {ctx.load_after:.2f})."
                ),
                evidence={"load_before": ctx.load_before, "load_after": ctx.load_after},
            )
        )

    if ctx.thermal_power_unstable is True:
        flags.append(
            ReliabilityFlag(
                code="thermal_power_instability",
                severity="warning",
                message="Thermal or power throttling observed during run.",
                evidence={"thermal_power_unstable": True},
            )
        )
    elif ctx.thermal_power_unstable is None:
        flags.append(
            ReliabilityFlag(
                code="thermal_power_not_observable",
                severity="info",
                message="Thermal/power state is not observable on this platform.",
                evidence={"observable": False},
            )
        )

    return flags
