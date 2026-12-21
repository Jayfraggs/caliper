"""Node.js `--heap-prof` V8 sampling heap profile adapter (L1)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode

_SOURCEMAP_NOTE = (
    "For TypeScript targets, `.heapprofile` frames reference compiled JS locations "
    "unless source maps are resolved separately."
)


class NodeHeapProfAdapter(ProfilerAdapter):
    """Node.js V8 sampling heap profiler (`--heap-prof`)."""

    name = "node-heap-prof"
    supported_modes = (ProfileMode.MEMORY, ProfileMode.ALLOCATION)
    overhead_disclosure = (
        "Node --heap-prof uses V8's sampling heap profiler; overhead is modest but "
        "sampled byte totals are estimates, not exact allocation counts."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("node")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="node executable not found on PATH",
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found node at {exe}",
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
        prof_dir = artifact_dir / "node_heap_prof"
        prof_dir.mkdir(parents=True, exist_ok=True)
        args = list(command)
        if args and Path(args[0]).name.startswith("node"):
            args = args[1:]
        argv = ("node", "--heap-prof", f"--heap-prof-dir={prof_dir}", *args)
        return ProfilerInvocation(argv=argv, output_files={"prof_dir": prof_dir})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr)
        prof_dir = output_files["prof_dir"]
        files = sorted(prof_dir.glob("*.heapprofile")) if prof_dir.is_dir() else []
        if not files:
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"No .heapprofile generated under {prof_dir}"],
            )
        data: dict[str, Any] = json.loads(files[0].read_text(encoding="utf-8"))
        head = data.get("head", {})

        by_location: Counter[str] = Counter()
        total_bytes = 0

        def _walk(node: dict[str, Any]) -> None:
            nonlocal total_bytes
            self_size = int(node.get("selfSize", 0) or 0)
            if self_size > 0:
                cf = node.get("callFrame", {})
                fn = str(cf.get("functionName") or "(anonymous)")
                url = str(cf.get("url") or "")
                line = cf.get("lineNumber")
                loc = f"{url}:{line} ({fn})" if url else fn
                by_location[loc] += self_size
                total_bytes += self_size
            for child in node.get("children", []):
                _walk(child)

        if isinstance(head, dict) and head:
            _walk(head)

        allocs = [
            AllocationHotspot(location=loc, size_bytes=size, count=0)
            for loc, size in by_location.most_common(25)
        ]
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            allocation_hotspots=allocs,
            peak_memory_bytes=total_bytes if total_bytes > 0 else None,
            warnings=[_SOURCEMAP_NOTE],
            metadata={
                "tool": "node-heap-prof",
                "heapprofile_file": files[0].name,
                "sampled_bytes_total": total_bytes,
                "real_tool_verified": self.real_tool_verified,
            },
        )
