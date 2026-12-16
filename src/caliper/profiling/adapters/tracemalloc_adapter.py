"""Python stdlib tracemalloc adapter (L6)."""

from __future__ import annotations

import json
import sys
from collections.abc import Sequence
from pathlib import Path

from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode

_TRACEMALLOC_RUNNER = """import json, os, runpy, sys, tracemalloc

out_path = sys.argv[1]
target = sys.argv[2:]
if target and os.path.basename(target[0]).startswith("python"):
    target = target[1:]

tracemalloc.start(25)
try:
    if len(target) >= 2 and target[0] == "-m":
        mod = target[1]
        sys.argv = [mod, *target[2:]]
        runpy.run_module(mod, run_name="__main__")
    elif target:
        script = target[0]
        sys.argv = target
        runpy.run_path(script, run_name="__main__")
finally:
    snap = tracemalloc.take_snapshot()
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    stats = snap.statistics("lineno")[:25]
    payload = {
        "current_bytes": current,
        "peak_bytes": peak,
        "hotspots": [
            {
                "location": str(st.traceback[0]),
                "size_bytes": int(st.size),
                "count": int(st.count),
            }
            for st in stats
        ],
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
"""


class TracemallocAdapter(ProfilerAdapter):
    name = "tracemalloc"
    supported_modes = (ProfileMode.MEMORY, ProfileMode.ALLOCATION)
    overhead_disclosure = (
        "tracemalloc hooks every Python memory allocation and slows execution "
        "substantially; timings during tracemalloc runs must not be used for speed."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            version=f"{sys.version_info.major}.{sys.version_info.minor}",
            reason="Python stdlib tracemalloc is always available",
            detail={"real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = (mode, work_dir)
        helper = artifact_dir / "caliper_tracemalloc_run.py"
        out_json = artifact_dir / "tracemalloc.json"
        argv = (sys.executable, str(helper), str(out_json), *command)
        return ProfilerInvocation(
            argv=argv,
            output_files={"snapshot": out_json},
            staged_files={helper: _TRACEMALLOC_RUNNER},
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr)
        snap_path = output_files["snapshot"]
        if not snap_path.is_file():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"tracemalloc snapshot missing: {snap_path}"],
            )
        data = json.loads(snap_path.read_text(encoding="utf-8"))
        hotspots = [
            AllocationHotspot(
                location=str(h["location"]),
                size_bytes=int(h["size_bytes"]),
                count=int(h["count"]),
            )
            for h in data.get("hotspots", [])
        ]
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            allocation_hotspots=hotspots,
            peak_memory_bytes=int(data.get("peak_bytes", 0)),
            metadata={"current_bytes": data.get("current_bytes")},
        )
