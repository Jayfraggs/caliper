"""Transparent 8-factor deterministic bottleneck ranking and finding builder."""

from __future__ import annotations

import math

from caliper.analysis.models import (
    AnalysisFinding,
    FactorContribution,
    RankedBottleneck,
)
from caliper.benchmarking.models import BenchmarkRun
from caliper.profiling.models import ProfileRecord

FACTOR_WEIGHTS: dict[str, float] = {
    "self_time_share": 0.25,
    "cumulative_time_share": 0.15,
    "call_frequency": 0.10,
    "allocation_pressure": 0.15,
    "allocation_count_pressure": 0.05,
    "io_wait_involvement": 0.10,
    "benchmark_tail_ratio": 0.10,
    "benchmark_variance_cv": 0.10,
}


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def rank_bottlenecks(
    profile: ProfileRecord,
    benchmark_run: BenchmarkRun | None = None,
    *,
    metric: str = "duration_ms",
) -> list[RankedBottleneck]:
    """Rank top functions in a ProfileRecord using 8 transparent deterministic factors."""
    if not profile.top_functions:
        return []

    duration = profile.duration_seconds if profile.duration_seconds > 0.0 else 1.0
    max_calls = max((tf.call_count or 0) for tf in profile.top_functions)
    max_alloc_bytes = max((h.size_bytes for h in profile.allocation_hotspots), default=0)
    max_alloc_count = max((h.count for h in profile.allocation_hotspots), default=0)

    # Benchmark-level tail & variance signals
    tail_ratio = 0.0
    variance_cv = 0.0
    if benchmark_run is not None and metric in benchmark_run.summaries:
        summary = benchmark_run.summaries[metric]
        if summary.median and summary.median > 0 and summary.p95.value is not None:
            tail_ratio = _clamp01((summary.p95.value / summary.median) - 1.0)
        if summary.cv is not None:
            variance_cv = _clamp01(summary.cv)

    scored: list[tuple[float, str, str | None, list[FactorContribution], list[str], list[str]]] = []

    for tf in profile.top_functions:
        self_share = _clamp01((tf.self_time_seconds or 0.0) / duration)
        cum_share = _clamp01((tf.cumulative_time_seconds or 0.0) / duration)
        call_freq = (
            _clamp01(math.log1p(tf.call_count or 0) / math.log1p(max_calls))
            if max_calls > 0
            else 0.0
        )

        # Match allocation hotspots by location or function name
        matched_bytes = 0
        matched_count = 0
        for h in profile.allocation_hotspots:
            if tf.name in h.location or (tf.location and tf.location in h.location):
                matched_bytes += h.size_bytes
                matched_count += h.count
        alloc_pressure = _clamp01(matched_bytes / max_alloc_bytes) if max_alloc_bytes > 0 else 0.0
        alloc_count_pressure = (
            _clamp01(matched_count / max_alloc_count) if max_alloc_count > 0 else 0.0
        )

        io_involved = (
            1.0
            if any(
                tf.name in str(w) or (tf.location and tf.location in str(w))
                for w in profile.io_waits
            )
            else 0.0
        )

        raw_factors: list[tuple[str, float, str]] = [
            (
                "self_time_share",
                self_share,
                f"self_time={tf.self_time_seconds or 0.0:.4f}s / {duration:.4f}s",
            ),
            (
                "cumulative_time_share",
                cum_share,
                f"cumulative_time={tf.cumulative_time_seconds or 0.0:.4f}s / {duration:.4f}s",
            ),
            (
                "call_frequency",
                call_freq,
                f"calls={tf.call_count or 0} (max={max_calls})",
            ),
            (
                "allocation_pressure",
                alloc_pressure,
                f"matched_alloc_bytes={matched_bytes} (max={max_alloc_bytes})",
            ),
            (
                "allocation_count_pressure",
                alloc_count_pressure,
                f"matched_alloc_count={matched_count} (max={max_alloc_count})",
            ),
            (
                "io_wait_involvement",
                io_involved,
                "referenced in profile io_waits" if io_involved > 0 else "no io_waits match",
            ),
            (
                "benchmark_tail_ratio",
                tail_ratio,
                f"p95/median-1={tail_ratio:.3f} for {metric}",
            ),
            (
                "benchmark_variance_cv",
                variance_cv,
                f"cv={variance_cv:.3f} for {metric}",
            ),
        ]

        contributions: list[FactorContribution] = []
        total = 0.0
        for name, raw_val, explanation in raw_factors:
            weight = FACTOR_WEIGHTS[name]
            weighted = round(raw_val * weight, 6)
            total += weighted
            contributions.append(
                FactorContribution(
                    factor=name,
                    raw_value=round(raw_val, 6),
                    weight=weight,
                    weighted_score=weighted,
                    explanation=explanation,
                )
            )

        observed_facts = [
            f"Function '{tf.name}' recorded {tf.self_time_seconds or 0.0:.4f}s self time "
            f"({self_share * 100:.1f}% of profile duration).",
        ]
        if matched_bytes > 0:
            observed_facts.append(
                f"Matched allocation hotspots totaling {matched_bytes} bytes "
                f"across {matched_count} allocations."
            )

        hypotheses: list[str] = []
        if self_share >= 0.2:
            hypotheses.append(
                f"Hypothesis: optimizing hot-path computation inside '{tf.name}' "
                "may reduce overall runtime."
            )
        if alloc_pressure >= 0.2:
            hypotheses.append(
                f"Hypothesis: reducing temporary allocations near '{tf.name}' "
                "may lower GC/allocator overhead."
            )
        if io_involved > 0:
            hypotheses.append(
                f"Hypothesis: batching or caching I/O in '{tf.name}' may reduce wait latency."
            )
        if not hypotheses:
            hypotheses.append(
                f"Hypothesis: inspect '{tf.name}' callers to confirm whether its cost is avoidable."
            )

        scored.append(
            (
                round(min(1.0, total), 6),
                tf.name,
                tf.location,
                contributions,
                observed_facts,
                hypotheses,
            )
        )

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        RankedBottleneck(
            rank=idx,
            name=name,
            location=location,
            total_score=score,
            factors=factors,
            observed_facts=facts,
            hypotheses=hyps,
        )
        for idx, (score, name, location, factors, facts, hyps) in enumerate(scored, start=1)
    ]


def build_analysis_finding(
    profile: ProfileRecord,
    benchmark_run: BenchmarkRun | None = None,
    *,
    metric: str = "duration_ms",
) -> AnalysisFinding:
    """Build a structured AnalysisFinding splitting observed facts from hypotheses."""
    ranked = rank_bottlenecks(profile, benchmark_run, metric=metric)
    observed_facts = [
        f"Profile {profile.id} ({profile.tool}, mode={profile.mode.value}) "
        f"ran for {profile.duration_seconds:.4f}s with {len(profile.top_functions)} top functions.",
    ]
    if benchmark_run is not None:
        observed_facts.append(
            f"Associated benchmark run {benchmark_run.id} ({benchmark_run.definition_name}) "
            f"completed with status '{benchmark_run.status.value}'."
        )

    inferences: list[str] = []
    hypotheses: list[str] = []
    recommendations: list[str] = []
    if ranked:
        top = ranked[0]
        top_factor = max(top.factors, key=lambda f: f.weighted_score)
        inferences.append(
            f"From profile {profile.id}, '{top.name}' ranks #1 (score {top.total_score:.3f}), "
            f"driven primarily by {top_factor.factor} ({top_factor.explanation})."
        )
        hypotheses.append(
            f"Primary candidate bottleneck is '{top.name}' (score {top.total_score:.3f}); "
            "verify with targeted profiling before modifying code."
        )
        recommendations.append(
            f"Inspect '{top.name}' (profile {profile.id}) and establish a benchmark baseline "
            "before applying a single isolated change."
        )
        if profile.allocation_hotspots:
            top_alloc = max(profile.allocation_hotspots, key=lambda h: h.size_bytes)
            recommendations.append(
                f"Review allocation hotspot '{top_alloc.location}' ({top_alloc.size_bytes} bytes, "
                f"profile {profile.id}) for avoidable temporary allocations."
            )
    else:
        inferences.append(
            f"Profile {profile.id} produced no ranked function entries to attribute cost."
        )
        hypotheses.append(
            "No top functions were recorded in the profile; "
            "capture a higher-frequency CPU or allocation profile."
        )
        recommendations.append(
            f"Re-run profiling for a longer workload than profile {profile.id} "
            "or switch to a higher-resolution profiler mode."
        )

    evidence_refs = [profile.id]
    if benchmark_run is not None:
        evidence_refs.append(benchmark_run.id)

    return AnalysisFinding(
        profile_id=profile.id,
        target=profile.target,
        observed_facts=observed_facts,
        inferences=inferences,
        hypotheses=hypotheses,
        recommendations=recommendations,
        evidence_refs=evidence_refs,
        ranked_bottlenecks=ranked,
    )
