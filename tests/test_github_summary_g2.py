"""Tests for G2 GitHub PR/step summary renderer and action.yml syntax."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from caliper.reporting import render_github_summary

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sample(
    verdict: str, *, benchmark: str = "micro", metric: str = "duration_ms"
) -> dict[str, Any]:
    return {
        "comparison_id": "cmp-0123456789abcdef",
        "benchmark": benchmark,
        "metric": metric,
        "baseline_median": 100.0,
        "candidate_median": 120.0,
        "baseline_samples": 25,
        "candidate_samples": 25,
        "worsening_pct": 20.0,
        "interval": {"lower_pct": 18.0, "upper_pct": 22.0},
        "verdict": verdict,
        "confidence": "high",
        "environment_comparability": "identical",
        "reasons": [f"reason for {verdict}"],
    }


@pytest.mark.parametrize("verdict", ["PASS", "WARNING", "FAIL", "INCONCLUSIVE", "BLOCKED"])
def test_render_github_summary_all_verdicts_and_deterministic(verdict: str) -> None:
    results = [_sample(verdict)]
    md1 = render_github_summary(results, artifact_url="https://example.com/run/1")
    md2 = render_github_summary(results, artifact_url="https://example.com/run/1")
    assert md1 == md2
    assert "<!-- caliper-summary -->" in md1
    assert f"**{verdict}**" in md1
    assert "Shared CI runners are noisy" in md1
    assert "<details>" in md1
    assert "https://example.com/run/1" in md1


def test_render_github_summary_mixed_priority_and_truncation() -> None:
    mixed = [
        _sample("PASS", metric="a"),
        _sample("WARNING", metric="b"),
        _sample("FAIL", metric="c"),
    ]
    md = render_github_summary(mixed)
    assert "## Caliper Performance Summary: **FAIL**" in md

    huge = [_sample("WARNING", benchmark=f"bench_{i}") for i in range(40)]
    clipped = render_github_summary(huge, max_chars=500)
    assert len(clipped) <= 500
    assert "truncated" in clipped


def test_render_github_summary_empty() -> None:
    md = render_github_summary([])
    assert "**INCONCLUSIVE**" in md
    assert "No regression comparisons were evaluated." in md


def test_action_and_example_yaml_valid() -> None:
    action = yaml.safe_load((REPO_ROOT / "action.yml").read_text(encoding="utf-8"))
    assert action["runs"]["using"] == "composite"
    assert action["inputs"]["comment"]["default"] == "false"
    example = yaml.safe_load(
        (REPO_ROOT / "docs" / "examples" / "caliper-regression.yml").read_text(encoding="utf-8")
    )
    assert "jobs" in example
