"""Node.js `--cpu-prof` V8 `.cpuprofile` adapter (L6)."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from caliper.execution import find_executable
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.profiling.adapters.base import (
    ParsedProfileOutput,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import ParseStatus, ProfileMode, TopFunction


class NodeCpuProfAdapter(ProfilerAdapter):
    name = "node-cpuprof"
    supported_modes = (ProfileMode.CPU,)
    overhead_disclosure = (
        "Node --cpu-prof samples the V8 isolate via inspector; minor sampling "
        "overhead applies and timings are not comparable to benchmarks."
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
        prof_dir = artifact_dir / "node_prof"
        prof_dir.mkdir(parents=True, exist_ok=True)
        args = list(command)
        if args and Path(args[0]).name.startswith("node"):
            args = args[1:]
        argv = ("node", "--cpu-prof", f"--cpu-prof-dir={prof_dir}", *args)
        return ProfilerInvocation(argv=argv, output_files={"prof_dir": prof_dir})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = (stdout, stderr)
        prof_dir = output_files["prof_dir"]
        files = sorted(prof_dir.glob("*.cpuprofile")) if prof_dir.is_dir() else []
        if not files:
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[f"No .cpuprofile generated under {prof_dir}"],
            )
        data = json.loads(files[0].read_text(encoding="utf-8"))
        nodes = {n["id"]: n for n in data.get("nodes", []) if "id" in n}
        samples = data.get("samples", [])
        deltas = data.get("timeDeltas", [])

        self_us: Counter[int] = Counter()
        hits: Counter[int] = Counter()
        for idx, nid in enumerate(samples):
            hits[nid] += 1
            dt = deltas[idx] if idx < len(deltas) else 0
            self_us[nid] += int(dt)

        top: list[TopFunction] = []
        for nid, us in self_us.most_common(25):
            node = nodes.get(nid, {})
            cf = node.get("callFrame", {})
            fn = str(cf.get("functionName") or "(anonymous)")
            url = str(cf.get("url") or "")
            line = cf.get("lineNumber")
            loc = f"{url}:{line}" if url else None
            top.append(
                TopFunction(
                    name=fn,
                    self_time_seconds=us / 1_000_000.0,
                    call_count=hits[nid],
                    location=loc,
                )
            )

        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top,
            metadata={"cpuprofile_file": files[0].name, "sample_count": len(samples)},
        )
