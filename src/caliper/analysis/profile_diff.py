"""Diagnostic profile diff comparing two stored ProfileRecords (I1).

Hard rule: a profile diff is **diagnostic evidence about where time or allocations
moved**, never a benchmark timing comparison and never a regression verdict.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from caliper.profiling.models import ParseStatus, ProfileMode, ProfileRecord

PROFILE_DIFF_SCHEMA = "caliper.profile-diff/1"


def _file_part(location: str | None) -> str:
    if not location:
        return ""
    # Strip trailing `:lineno` so moved lines still align honestly.
    parts = location.rsplit(":", 1)
    if len(parts) == 2 and parts[1].isdigit():
        return parts[0]
    return location


def _align_functions(
    record: ProfileRecord,
) -> tuple[dict[tuple[str, str], dict[str, Any]], list[str]]:
    grouped: dict[tuple[str, str], list[Any]] = defaultdict(list)
    for fn in record.top_functions:
        key = (fn.name, _file_part(fn.location))
        grouped[key].append(fn)

    aligned: dict[tuple[str, str], dict[str, Any]] = {}
    ambiguous: list[str] = []
    for key, items in grouped.items():
        if len(items) > 1:
            ambiguous.append(f"{key[0]} ({key[1] or 'unknown'})")
        self_t = sum(float(i.self_time_seconds or 0.0) for i in items)
        calls = sum(int(i.call_count or 0) for i in items)
        aligned[key] = {
            "name": key[0],
            "file": key[1],
            "self_time_seconds": self_t,
            "call_count": calls,
        }
    return aligned, ambiguous


def _diff_memory_profiles(
    baseline: ProfileRecord,
    candidate: ProfileRecord,
    *,
    top: int,
    min_share_change_pct: float,
    warnings: list[str],
) -> dict[str, Any]:
    base_map = {a.location: a for a in baseline.allocation_hotspots}
    cand_map = {a.location: a for a in candidate.allocation_hotspots}
    base_total = sum(a.size_bytes for a in baseline.allocation_hotspots)
    cand_total = sum(a.size_bytes for a in candidate.allocation_hotspots)

    increases: list[dict[str, Any]] = []
    decreases: list[dict[str, Any]] = []
    new_locs: list[dict[str, Any]] = []
    removed_locs: list[dict[str, Any]] = []
    unchanged_hot: list[dict[str, Any]] = []

    for loc in sorted(set(base_map) | set(cand_map)):
        b = base_map.get(loc)
        c = cand_map.get(loc)
        if b is None and c is not None:
            new_locs.append(
                {
                    "location": loc,
                    "candidate_bytes": c.size_bytes,
                    "candidate_share_pct": round((c.size_bytes / cand_total * 100.0), 2)
                    if cand_total > 0
                    else 0.0,
                }
            )
            continue
        if c is None and b is not None:
            removed_locs.append(
                {
                    "location": loc,
                    "baseline_bytes": b.size_bytes,
                    "baseline_share_pct": round((b.size_bytes / base_total * 100.0), 2)
                    if base_total > 0
                    else 0.0,
                }
            )
            continue
        assert b is not None and c is not None
        b_share = (b.size_bytes / base_total * 100.0) if base_total > 0 else 0.0
        c_share = (c.size_bytes / cand_total * 100.0) if cand_total > 0 else 0.0
        d_share = round(c_share - b_share, 2)
        entry = {
            "location": loc,
            "baseline_bytes": b.size_bytes,
            "candidate_bytes": c.size_bytes,
            "delta_bytes": c.size_bytes - b.size_bytes,
            "baseline_share_pct": round(b_share, 2),
            "candidate_share_pct": round(c_share, 2),
            "delta_share_pct": d_share,
        }
        if abs(d_share) < min_share_change_pct or (c.size_bytes == b.size_bytes and d_share == 0.0):
            unchanged_hot.append(entry)
        elif d_share > 0 or c.size_bytes > b.size_bytes:
            increases.append(entry)
        else:
            decreases.append(entry)

    increases.sort(key=lambda e: (-abs(e["delta_share_pct"]), -e["delta_bytes"], e["location"]))
    decreases.sort(key=lambda e: (-abs(e["delta_share_pct"]), e["delta_bytes"], e["location"]))
    unchanged_hot.sort(key=lambda e: (-e["candidate_share_pct"], e["location"]))

    return {
        "schema": PROFILE_DIFF_SCHEMA,
        "diagnostic_only": True,
        "tool": baseline.tool,
        "mode": baseline.mode.value,
        "baseline_profile_id": baseline.id,
        "candidate_profile_id": candidate.id,
        "baseline_hashes": dict(baseline.original_hashes),
        "candidate_hashes": dict(candidate.original_hashes),
        "warnings": warnings,
        "increases": increases[:top],
        "decreases": decreases[:top],
        "new": new_locs[:top],
        "removed": removed_locs[:top],
        "unchanged_hot": unchanged_hot[:top],
        "findings": _build_findings(baseline, candidate, increases, is_memory=True),
    }


def _build_findings(
    baseline: ProfileRecord,
    candidate: ProfileRecord,
    increases: list[dict[str, Any]],
    *,
    is_memory: bool,
) -> list[dict[str, Any]]:
    if not increases:
        return []
    top_inc = increases[0]
    if is_memory:
        obs = (
            f"{top_inc['location']} rose from {top_inc['baseline_share_pct']}% to "
            f"{top_inc['candidate_share_pct']}% of sampled allocations "
            f"({top_inc['baseline_bytes']} -> {top_inc['candidate_bytes']} B)."
        )
        name = str(top_inc["location"])
    else:
        obs = (
            f"{top_inc['name']} rose from {top_inc['baseline_share_pct']}% to "
            f"{top_inc['candidate_share_pct']}% of self time "
            f"(calls {top_inc['baseline_calls']} -> {top_inc['candidate_calls']})."
        )
        name = str(top_inc["name"])
    return [
        {
            "observed": obs,
            "inference": "Likely contributor if the corresponding benchmark regressed.",
            "hypothesis": f"Added work or allocations may be occurring inside `{name}`.",
            "recommendation": (
                f"Inspect `{name}` and verify any optimisation with a benchmark comparison "
                "(profile diffs are diagnostic only, never regression verdicts)."
            ),
            "evidence": {
                "baseline_profile_id": baseline.id,
                "candidate_profile_id": candidate.id,
                "baseline_hashes": dict(baseline.original_hashes),
                "candidate_hashes": dict(candidate.original_hashes),
            },
        }
    ]


def diff_profiles(
    baseline: ProfileRecord,
    candidate: ProfileRecord,
    *,
    top: int = 10,
    min_share_change_pct: float = 0.0,
) -> dict[str, Any]:
    """Compare two parsed `ProfileRecord`s of the same tool and mode."""
    if baseline.tool != candidate.tool:
        raise ValueError(
            f"Cannot diff profiles from different tools: {baseline.tool!r} vs {candidate.tool!r}."
        )
    if baseline.mode != candidate.mode:
        raise ValueError(
            f"Cannot diff profiles with different modes: "
            f"{baseline.mode.value!r} vs {candidate.mode.value!r}."
        )
    if baseline.parse_status != ParseStatus.PARSED or candidate.parse_status != ParseStatus.PARSED:
        raise ValueError("Both profiles must have parse_status='parsed' to diff.")

    warnings: list[str] = [
        "Diagnostic only: profile diffs indicate where time/allocations moved, "
        "not a benchmark timing comparison or regression verdict."
    ]
    if baseline.target != candidate.target:
        warnings.append(f"Different targets: {baseline.target!r} vs {candidate.target!r}.")
    if baseline.tool_version != candidate.tool_version:
        warnings.append(
            f"Different tool versions: {baseline.tool_version!r} vs {candidate.tool_version!r}."
        )

    if baseline.mode in (ProfileMode.MEMORY, ProfileMode.ALLOCATION):
        return _diff_memory_profiles(
            baseline,
            candidate,
            top=top,
            min_share_change_pct=min_share_change_pct,
            warnings=warnings,
        )

    base_map, base_ambig = _align_functions(baseline)
    cand_map, cand_ambig = _align_functions(candidate)
    if base_ambig or cand_ambig:
        warnings.append(
            "Ambiguous duplicate function/file keys aggregated: "
            + ", ".join(sorted(set(base_ambig + cand_ambig)))
        )

    base_total = sum(v["self_time_seconds"] for v in base_map.values())
    cand_total = sum(v["self_time_seconds"] for v in cand_map.values())

    increases: list[dict[str, Any]] = []
    decreases: list[dict[str, Any]] = []
    new_fns: list[dict[str, Any]] = []
    removed_fns: list[dict[str, Any]] = []
    unchanged_hot: list[dict[str, Any]] = []

    for key in sorted(set(base_map) | set(cand_map)):
        b = base_map.get(key)
        c = cand_map.get(key)
        if b is None and c is not None:
            new_fns.append(
                {
                    "name": c["name"],
                    "file": c["file"],
                    "candidate_self_time_seconds": round(c["self_time_seconds"], 6),
                    "candidate_share_pct": round(c["self_time_seconds"] / cand_total * 100.0, 2)
                    if cand_total > 0
                    else 0.0,
                    "candidate_calls": c["call_count"],
                }
            )
            continue
        if c is None and b is not None:
            removed_fns.append(
                {
                    "name": b["name"],
                    "file": b["file"],
                    "baseline_self_time_seconds": round(b["self_time_seconds"], 6),
                    "baseline_share_pct": round(b["self_time_seconds"] / base_total * 100.0, 2)
                    if base_total > 0
                    else 0.0,
                    "baseline_calls": b["call_count"],
                }
            )
            continue
        assert b is not None and c is not None
        b_share = (b["self_time_seconds"] / base_total * 100.0) if base_total > 0 else 0.0
        c_share = (c["self_time_seconds"] / cand_total * 100.0) if cand_total > 0 else 0.0
        d_share = round(c_share - b_share, 2)
        d_time = round(c["self_time_seconds"] - b["self_time_seconds"], 6)
        b_per_call = (b["self_time_seconds"] / b["call_count"]) if b["call_count"] > 0 else None
        c_per_call = (c["self_time_seconds"] / c["call_count"]) if c["call_count"] > 0 else None
        per_call_ratio = (
            round(c_per_call / b_per_call, 2)
            if b_per_call is not None and c_per_call is not None and b_per_call > 0
            else None
        )
        entry = {
            "name": key[0],
            "file": key[1],
            "baseline_self_time_seconds": round(b["self_time_seconds"], 6),
            "candidate_self_time_seconds": round(c["self_time_seconds"], 6),
            "delta_self_time_seconds": d_time,
            "baseline_share_pct": round(b_share, 2),
            "candidate_share_pct": round(c_share, 2),
            "delta_share_pct": d_share,
            "baseline_calls": b["call_count"],
            "candidate_calls": c["call_count"],
            "per_call_ratio": per_call_ratio,
        }
        if abs(d_share) < min_share_change_pct or (d_share == 0.0 and d_time == 0.0):
            unchanged_hot.append(entry)
        elif d_share > 0 or (d_share == 0.0 and d_time > 0):
            increases.append(entry)
        else:
            decreases.append(entry)

    increases.sort(
        key=lambda e: (-abs(e["delta_share_pct"]), -abs(e["delta_self_time_seconds"]), e["name"])
    )
    decreases.sort(
        key=lambda e: (-abs(e["delta_share_pct"]), -abs(e["delta_self_time_seconds"]), e["name"])
    )
    unchanged_hot.sort(key=lambda e: (-e["candidate_share_pct"], e["name"]))

    return {
        "schema": PROFILE_DIFF_SCHEMA,
        "diagnostic_only": True,
        "tool": baseline.tool,
        "mode": baseline.mode.value,
        "baseline_profile_id": baseline.id,
        "candidate_profile_id": candidate.id,
        "baseline_hashes": dict(baseline.original_hashes),
        "candidate_hashes": dict(candidate.original_hashes),
        "warnings": warnings,
        "increases": increases[:top],
        "decreases": decreases[:top],
        "new": new_fns[:top],
        "removed": removed_fns[:top],
        "unchanged_hot": unchanged_hot[:top],
        "findings": _build_findings(baseline, candidate, increases, is_memory=False),
    }
