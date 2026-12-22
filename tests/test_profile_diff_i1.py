"""Tests for I1: diagnostic profile diff, alignment honesty, memory mode, and run linking."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from caliper.analysis import PROFILE_DIFF_SCHEMA, diff_profiles
from caliper.profiling.models import (
    AllocationHotspot,
    ParseStatus,
    ProfileMode,
    ProfileRecord,
    ProfileStatus,
    TopFunction,
)


def _make_profile(
    pid: str,
    *,
    tool: str = "cprofile",
    mode: ProfileMode = ProfileMode.CPU,
    top_functions: list[TopFunction] | None = None,
    allocation_hotspots: list[AllocationHotspot] | None = None,
    related_run_id: str | None = None,
) -> ProfileRecord:
    now = datetime.now(UTC)
    return ProfileRecord(
        id=pid,
        project_id="proj-1",
        tool=tool,
        tool_version="3.12",
        mode=mode,
        target="work.py",
        environment_id="env-1",
        started_at=now,
        ended_at=now,
        duration_seconds=1.0,
        status=ProfileStatus.COMPLETED,
        overhead_disclosure="cProfile adds instrumentation overhead.",
        original_hashes={"raw": "a" * 64},
        parse_status=ParseStatus.PARSED,
        top_functions=top_functions or [],
        allocation_hotspots=allocation_hotspots or [],
        related_run_id=related_run_id,
    )


def test_cpu_profile_diff_ranks_increase_and_handles_rename() -> None:
    base = _make_profile(
        "prof-1",
        top_functions=[
            TopFunction(name="parse", self_time_seconds=0.12, call_count=100, location="p.py:10"),
            TopFunction(name="old_fn", self_time_seconds=0.88, call_count=10, location="p.py:50"),
        ],
        related_run_id="run-base",
    )
    cand = _make_profile(
        "prof-2",
        top_functions=[
            TopFunction(name="parse", self_time_seconds=0.50, call_count=100, location="p.py:12"),
            TopFunction(name="new_fn", self_time_seconds=0.50, call_count=10, location="p.py:55"),
        ],
        related_run_id="run-cand",
    )
    res = diff_profiles(base, cand)
    assert res["schema"] == PROFILE_DIFF_SCHEMA
    assert res["diagnostic_only"] is True
    assert res["increases"][0]["name"] == "parse"
    assert res["increases"][0]["delta_share_pct"] == 38.0
    assert res["increases"][0]["per_call_ratio"] == pytest.approx(4.17, abs=0.01)
    assert [n["name"] for n in res["new"]] == ["new_fn"]
    assert [r["name"] for r in res["removed"]] == ["old_fn"]
    assert res["findings"][0]["evidence"]["baseline_profile_id"] == "prof-1"
    assert base.related_run_id == "run-base"


def test_identical_profiles_and_precondition_errors() -> None:
    p = _make_profile(
        "prof-a",
        top_functions=[TopFunction(name="hot", self_time_seconds=1.0, call_count=5)],
    )
    same = diff_profiles(p, p)
    assert same["increases"] == []
    assert same["decreases"] == []
    assert same["new"] == []
    assert same["removed"] == []

    other_tool = _make_profile("prof-b", tool="pyspy")
    with pytest.raises(ValueError, match="different tools"):
        diff_profiles(p, other_tool)

    other_mode = _make_profile("prof-c", mode=ProfileMode.MEMORY)
    with pytest.raises(ValueError, match="different modes"):
        diff_profiles(p, other_mode)


def test_memory_profile_diff() -> None:
    b = _make_profile(
        "prof-m1",
        tool="tracemalloc",
        mode=ProfileMode.MEMORY,
        allocation_hotspots=[
            AllocationHotspot(location="buf.py:1", size_bytes=100, count=10),
            AllocationHotspot(location="io.py:2", size_bytes=900, count=5),
        ],
    )
    c = _make_profile(
        "prof-m2",
        tool="tracemalloc",
        mode=ProfileMode.MEMORY,
        allocation_hotspots=[
            AllocationHotspot(location="buf.py:1", size_bytes=600, count=20),
            AllocationHotspot(location="io.py:2", size_bytes=400, count=5),
        ],
    )
    res = diff_profiles(b, c)
    assert res["increases"][0]["location"] == "buf.py:1"
    assert res["increases"][0]["delta_share_pct"] == 50.0
    assert res["decreases"][0]["location"] == "io.py:2"
