"""Shared Speedscope JSON parser reused across py-spy and dotnet-trace (L2)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from caliper.profiling.models import TopFunction


def parse_speedscope_json(data: dict[str, Any], *, max_functions: int = 25) -> list[TopFunction]:
    """Extract self-sample top functions from a Speedscope JSON document."""
    shared = data.get("shared", {})
    frames: list[dict[str, Any]] = shared.get("frames", [])
    profiles: list[dict[str, Any]] = data.get("profiles", [])

    self_weight: Counter[int] = Counter()
    hits: Counter[int] = Counter()

    for prof in profiles:
        ptype = prof.get("type") or ("sampled" if "samples" in prof else None)
        if ptype == "sampled":
            weights = prof.get("weights", [])
            for idx, stack in enumerate(prof.get("samples", [])):
                if not stack:
                    continue
                leaf = int(stack[-1])
                w = float(weights[idx]) if idx < len(weights) else 1.0
                self_weight[leaf] += int(w) if w.is_integer() else 1
                hits[leaf] += 1
        elif ptype == "evented":
            open_stack: list[list[float]] = []  # [frame_idx, start_at, child_elapsed]
            for ev in prof.get("events", []):
                et = ev.get("type")
                frame = int(ev.get("frame", -1))
                at = float(ev.get("at", 0.0))
                if et == "O":
                    open_stack.append([float(frame), at, 0.0])
                elif et == "C" and open_stack:
                    start_frame_f, start_at, child_elapsed = open_stack.pop()
                    start_frame = int(start_frame_f)
                    total_elapsed = max(0.0, at - start_at)
                    self_elapsed = max(0.0, total_elapsed - child_elapsed)
                    if open_stack:
                        open_stack[-1][2] += total_elapsed
                    if start_frame >= 0:
                        self_weight[start_frame] += int(self_elapsed)
                        hits[start_frame] += 1

    top: list[TopFunction] = []
    for frame_idx, weight in self_weight.most_common(max_functions):
        frame_info = frames[frame_idx] if 0 <= frame_idx < len(frames) else {}
        name = str(frame_info.get("name", f"frame-{frame_idx}"))
        fname = str(frame_info.get("file", ""))
        line = frame_info.get("line")
        loc = f"{fname}:{line}" if fname else None
        top.append(
            TopFunction(
                name=name,
                self_time_seconds=float(weight) if weight else None,
                call_count=hits[frame_idx],
                location=loc,
            )
        )
    return top
