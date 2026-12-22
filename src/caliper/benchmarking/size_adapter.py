"""Artifact size measurement, deterministic double-check, and exact comparison (T3, D-32/D-42).

Honest scope (D-42): file/bundle/wheel sizes are deterministic. Build time and
startup time are NOT deterministic and belong in the statistical timing pipeline.
"""

from __future__ import annotations

import gzip
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from caliper.benchmarking.models import MetricDirection

GZIP_LEVEL = 9

_UNIT_MULTIPLIERS: dict[str, int] = {
    "": 1,
    "b": 1,
    "kb": 1000,
    "mb": 1000**2,
    "gb": 1000**3,
    "kib": 1024,
    "mib": 1024**2,
    "gib": 1024**3,
}

_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]*)\s*$")


def parse_size_threshold(raw: int | float | str) -> float:
    """Parse a numeric or unit-suffixed size threshold (e.g. `250KiB`, `1.5MiB`) into bytes."""
    if isinstance(raw, (int, float)):
        if raw < 0:
            raise ValueError(f"Size threshold must be non-negative, got {raw}.")
        return float(raw)
    m = _SIZE_RE.match(raw)
    if not m:
        raise ValueError(f"Invalid size threshold syntax: {raw!r}.")
    val = float(m.group(1))
    unit = m.group(2).lower()
    if unit not in _UNIT_MULTIPLIERS:
        raise ValueError(f"Unknown size unit {m.group(2)!r} in {raw!r}.")
    return val * _UNIT_MULTIPLIERS[unit]


def _ensure_within_root(path: Path, root: Path) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as exc:
        raise ValueError(f"Artifact path {path} escapes project root {root}.") from exc
    return resolved


def measure_artifact_glob(
    project_root: Path,
    pattern: str,
    measures: Sequence[str] = ("size_bytes", "gzip_bytes", "file_count"),
) -> dict[str, float]:
    """Measure matched files inside `project_root`, rejecting escapes and empty matches."""
    if pattern.startswith(("/", "\\")) or Path(pattern).is_absolute():
        raise ValueError(f"Artifact glob must be project-relative, got {pattern!r}.")
    if ".." in Path(pattern).parts:
        raise ValueError(f"Artifact glob must not contain '..': {pattern!r}.")

    root_resolved = project_root.resolve()
    candidates = sorted(project_root.glob(pattern))
    files: list[Path] = []
    for entry in candidates:
        safe = _ensure_within_root(entry, root_resolved)
        if safe.is_file():
            files.append(safe)
        elif safe.is_dir():
            for child in sorted(safe.rglob("*")):
                child_safe = _ensure_within_root(child, root_resolved)
                if child_safe.is_file():
                    files.append(child_safe)

    if not files:
        raise ValueError(f"Artifact glob {pattern!r} matched no files under {project_root}.")

    total_size = 0
    total_gzip = 0
    want_gzip = "gzip_bytes" in measures
    for f in files:
        raw = f.read_bytes()
        total_size += len(raw)
        if want_gzip:
            total_gzip += len(gzip.compress(raw, compresslevel=GZIP_LEVEL, mtime=0))

    result: dict[str, float] = {}
    if "size_bytes" in measures:
        result["size_bytes"] = float(total_size)
    if "gzip_bytes" in measures:
        result["gzip_bytes"] = float(total_gzip)
    if "file_count" in measures:
        result["file_count"] = float(len(files))
    return result


def measure_deterministic_double(
    measure_fn: Callable[[], dict[str, float]],
) -> tuple[dict[str, list[float]], list[str]]:
    """Measure twice independently; flag `non_deterministic_measurement` if results differ."""
    first = measure_fn()
    second = measure_fn()
    keys = sorted(set(first.keys()) | set(second.keys()))
    series: dict[str, list[float]] = {}
    flags: list[str] = []
    for k in keys:
        v1 = first.get(k)
        v2 = second.get(k)
        if v1 is not None and v2 is not None and v1 == v2:
            series[k] = [v1]
        else:
            series[k] = [v for v in (v1, v2) if v is not None]
            if "non_deterministic_measurement" not in flags:
                flags.append("non_deterministic_measurement")
    return series, flags


def evaluate_deterministic_comparison(
    baseline_val: float,
    candidate_val: float,
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    warning_pct: float | None = None,
    fail_pct: float | None = None,
    warning_abs: float | None = None,
    fail_abs: float | None = None,
    env_status: str = "identical",
) -> dict[str, Any]:
    """Compare two deterministic values exactly (no bootstrap CI or sample-count INCONCLUSIVE)."""
    delta_abs = (
        candidate_val - baseline_val
        if direction == MetricDirection.LOWER_IS_BETTER
        else baseline_val - candidate_val
    )
    delta_pct = (delta_abs / baseline_val * 100.0) if baseline_val > 0 else 0.0

    reasons = ["deterministic metric; no sampling"]
    if env_status == "different":
        reasons.append("environment differs; toolchain changes may alter artifact size")
        return {
            "verdict": "INCONCLUSIVE",
            "delta_abs": round(delta_abs, 4),
            "delta_pct": round(delta_pct, 4),
            "reasons": reasons,
            "summary_status": "not_applicable_deterministic",
        }

    fail_hit = (fail_pct is not None and delta_pct > fail_pct) or (
        fail_abs is not None and delta_abs > fail_abs
    )
    warn_hit = (warning_pct is not None and delta_pct > warning_pct) or (
        warning_abs is not None and delta_abs > warning_abs
    )

    if fail_hit:
        verdict = "FAIL"
        reasons.append(f"worsening {delta_pct:.2f}% ({delta_abs:g}) exceeded fail threshold")
    elif warn_hit:
        verdict = "WARNING"
        reasons.append(f"worsening {delta_pct:.2f}% ({delta_abs:g}) exceeded warning threshold")
    else:
        verdict = "PASS"

    return {
        "verdict": verdict,
        "delta_abs": round(delta_abs, 4),
        "delta_pct": round(delta_pct, 4),
        "reasons": reasons,
        "summary_status": "not_applicable_deterministic",
    }


def _make_size_adapter_class() -> type[Any]:
    from caliper.benchmarking.adapters.base import (
        AdapterInvocation,
        BenchmarkAdapter,
        MetricSeries,
        ParsedAdapterOutput,
    )
    from caliper.benchmarking.models import BenchmarkDefinition, SamplingPlan
    from caliper.models import CapabilityResult, CapabilityStatus

    class _SizeAdapter(BenchmarkAdapter):
        name = "size"
        category_support = "native"
        required_tools = ()
        sampling_honor_mode = "exact"
        warmup_note = "Deterministic artifact size measurement (double-measured once per run)."
        real_tool_verified = True

        def detect(self) -> CapabilityResult:
            return CapabilityResult(
                name=self.name,
                category="benchmark",
                status=CapabilityStatus.AVAILABLE,
                reason="Built-in deterministic artifact size measurer (stdlib only).",
                detail={"implemented": True, "real_tool_verified": True},
            )

        def build_invocation(
            self,
            definition: BenchmarkDefinition,
            plan: SamplingPlan,
            work_dir: Path,
            artifact_dir: Path,
        ) -> AdapterInvocation:
            _ = (plan, work_dir, artifact_dir)
            cmd = definition.build_command or definition.command
            return AdapterInvocation(argv=tuple(cmd), repeats=1)

        def parse(
            self,
            stdout: str,
            stderr: str,
            output_files: dict[str, Path],
        ) -> ParsedAdapterOutput:
            _ = (stdout, stderr, output_files)
            return ParsedAdapterOutput(
                metrics={"bundle.size_bytes": MetricSeries(unit="B", samples=[])}
            )

    return _SizeAdapter


SizeAdapter = _make_size_adapter_class()
