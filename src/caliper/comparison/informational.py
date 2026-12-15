"""Informational run comparison (L7, D-14: no verdict language)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from caliper.benchmarking import (
    BenchmarkRun,
    ConfidenceInterval,
    MetricDirection,
    ReliabilityFlag,
)
from caliper.environment import EnvironmentComparison, EnvironmentRecord, compare_environments


class MetricDelta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    metric: str
    unit: str
    direction: MetricDirection
    baseline_count: int
    candidate_count: int
    baseline_median: float | None
    candidate_median: float | None
    baseline_median_ci: ConfidenceInterval | None = None
    candidate_median_ci: ConfidenceInterval | None = None
    absolute_difference: float | None = None
    percent_difference: float | None = None
    neutral_description: str


class InformationalComparison(BaseModel):
    """Neutral comparison between two completed runs (no PASS/FAIL/WARNING verdicts)."""

    model_config = ConfigDict(extra="forbid")

    baseline_id: str
    candidate_id: str
    definition_fingerprint_match: bool
    environment_comparability: EnvironmentComparison | None = None
    environment_note: str | None = None
    metrics: list[MetricDelta] = Field(default_factory=list)
    baseline_flags: list[ReliabilityFlag] = Field(default_factory=list)
    candidate_flags: list[ReliabilityFlag] = Field(default_factory=list)


def _describe_delta(
    base_med: float | None,
    cand_med: float | None,
    direction: MetricDirection,
) -> tuple[float | None, float | None, str]:
    if base_med is None or cand_med is None:
        return None, None, "median not computable for one or both runs"
    abs_diff = cand_med - base_med
    if base_med == 0.0:
        pct_diff = None
        rel_phrase = f"changed by {abs_diff:+.4g} units"
    else:
        pct_diff = (abs_diff / abs(base_med)) * 100.0
        if abs(pct_diff) < 1e-9:
            rel_phrase = "median 0.00% unchanged"
        elif pct_diff > 0:
            rel_phrase = f"median {pct_diff:.2f}% higher"
        else:
            rel_phrase = f"median {abs(pct_diff):.2f}% lower"
    dir_note = (
        "lower is better" if direction == MetricDirection.LOWER_IS_BETTER else "higher is better"
    )
    return abs_diff, pct_diff, f"{rel_phrase} ({dir_note})"


def compare_runs(
    baseline: BenchmarkRun,
    candidate: BenchmarkRun,
    *,
    baseline_env: EnvironmentRecord | None = None,
    candidate_env: EnvironmentRecord | None = None,
) -> InformationalComparison:
    """Compare two benchmark runs neutrally without thresholds or verdicts."""
    env_comp: EnvironmentComparison | None = None
    env_note: str | None = None
    if baseline_env is not None and candidate_env is not None:
        env_comp = compare_environments(baseline_env, candidate_env)
    else:
        env_note = "environment records not provided; comparability unknown"

    deltas: list[MetricDelta] = []
    shared_metrics = [m for m in baseline.summaries if m in candidate.summaries]
    for m in shared_metrics:
        b_sum = baseline.summaries[m]
        c_sum = candidate.summaries[m]
        abs_d, pct_d, desc = _describe_delta(b_sum.median, c_sum.median, b_sum.direction)
        deltas.append(
            MetricDelta(
                metric=m,
                unit=b_sum.unit,
                direction=b_sum.direction,
                baseline_count=b_sum.count,
                candidate_count=c_sum.count,
                baseline_median=b_sum.median,
                candidate_median=c_sum.median,
                baseline_median_ci=b_sum.median_ci,
                candidate_median_ci=c_sum.median_ci,
                absolute_difference=abs_d,
                percent_difference=pct_d,
                neutral_description=desc,
            )
        )

    return InformationalComparison(
        baseline_id=baseline.id,
        candidate_id=candidate.id,
        definition_fingerprint_match=(
            baseline.definition_fingerprint == candidate.definition_fingerprint
        ),
        environment_comparability=env_comp,
        environment_note=env_note,
        metrics=deltas,
        baseline_flags=list(baseline.reliability_flags),
        candidate_flags=list(candidate.reliability_flags),
    )
