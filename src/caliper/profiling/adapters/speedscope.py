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
        ptype = prof.get("type")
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
            open_stack: list[tuple[int, float]] = []
            for ev in prof.get("events", []):
                et = ev.get("type")
                frame = int(ev.get("frame", -1))
                at = float(ev.get("at", 0.0))
                if et == "O":
                    open_stack.append((frame, at))
                elif et == "C" and open_stack:
                    start_frame, start_at = open_stack.pop()
                    if start_frame >= 0:
                        self_weight[start_frame] += max(0, int(at - start_at))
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
