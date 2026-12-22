"""Java Flight Recorder (JFR) profiler adapter (L2, OpenJDK 11+)."""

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
    PostProcessStep,
    ProfilerAdapter,
    ProfilerInvocation,
)
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode, TopFunction

_MAX_EVENTS = 50_000


class JfrAdapter(ProfilerAdapter):
    """JDK Flight Recorder adapter using `-XX:StartFlightRecording` + `jfr print --json`."""

    name = "jfr"
    supported_modes = (ProfileMode.CPU, ProfileMode.MEMORY, ProfileMode.ALLOCATION)
    platforms = ("linux", "macos", "windows")
    required_permissions = "standard user (JDK 11+)"
    overhead_disclosure = (
        "JFR uses JVM safepoint/async sampling with low overhead (typically <1-2% for "
        "default/profile settings). Timings are not directly comparable to microbenchmarks."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        java_exe = find_executable("java")
        jfr_exe = find_executable("jfr")
        if java_exe is None or jfr_exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="java or jfr executable not found on PATH (requires JDK 11+).",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found java at {java_exe} and jfr at {jfr_exe}.",
            detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = (mode, work_dir)
        jfr_path = artifact_dir / "recording.jfr"
        jfr_json_path = artifact_dir / "recording.jfr.json"
        args = list(command)
        if args and Path(args[0]).name.startswith("java"):
            args = args[1:]
        rec_opt = f"-XX:StartFlightRecording=filename={jfr_path},dumponexit=true,settings=profile"
        argv = ("java", rec_opt, *args)
        post = (
            PostProcessStep(
                output_key="jfr_json",
                argv=(
                    "jfr",
                    "print",
                    "--json",
                    "--events",
                    "jdk.ExecutionSample,jdk.ObjectAllocationSample,jdk.ObjectAllocationInNewTLAB",
                    str(jfr_path),
                ),
                stdout_path=jfr_json_path,
            ),
        )
        return ProfilerInvocation(
            argv=argv,
            output_files={"jfr_file": jfr_path, "jfr_json": jfr_json_path},
            post_commands=post,
        )

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        json_path = output_files.get("jfr_json")
        raw_text = (
            json_path.read_text(encoding="utf-8")
            if json_path is not None and json_path.exists()
            else stdout
        )
        if not raw_text.strip():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=[
                    "Empty JFR JSON output. Run `jfr print --json --events "
                    "jdk.ExecutionSample,jdk.ObjectAllocationSample <recording.jfr>`."
                ],
            )
        doc: dict[str, Any] = json.loads(raw_text)
        events: list[dict[str, Any]] = doc.get("recording", {}).get("events", [])
        truncated = False
        if len(events) > _MAX_EVENTS:
            events = events[:_MAX_EVENTS]
            truncated = True

        exec_hits: Counter[str] = Counter()
        exec_total_hits: Counter[str] = Counter()
        alloc_bytes: Counter[str] = Counter()
        alloc_counts: Counter[str] = Counter()

        def _frame_label(frame: dict[str, Any]) -> str:
            method = frame.get("method") or {}
            typ = method.get("type") or {}
            cls_name = str(typ.get("name", ""))
            m_name = str(method.get("name", "<unknown>"))
            return f"{cls_name}.{m_name}" if cls_name else m_name

        for ev in events:
            etype = ev.get("type", "")
            vals = ev.get("values", {})
            st = vals.get("stackTrace") or {}
            frames = st.get("frames") or []
            if not frames:
                continue
            label = _frame_label(frames[0])

            if etype == "jdk.ExecutionSample":
                exec_hits[label] += 1
                seen: set[str] = set()
                for fr in frames:
                    fl = _frame_label(fr)
                    if fl not in seen:
                        seen.add(fl)
                        exec_total_hits[fl] += 1
            elif etype in ("jdk.ObjectAllocationSample", "jdk.ObjectAllocationInNewTLAB"):
                weight = int(vals.get("weight", vals.get("allocationSize", 0)) or 0)
                alloc_bytes[label] += weight
                alloc_counts[label] += 1

        total_exec = sum(exec_hits.values()) or 1
        top_fns = [
            TopFunction(
                name=name,
                call_count=count,
                self_time_seconds=count / total_exec,
                cumulative_time_seconds=exec_total_hits[name] / total_exec,
            )
            for name, count in exec_hits.most_common(25)
        ]
        allocs = [
            AllocationHotspot(location=loc, size_bytes=size, count=alloc_counts[loc])
            for loc, size in alloc_bytes.most_common(25)
        ]
        warnings: list[str] = []
        if truncated:
            warnings.append(f"JFR event list truncated to {_MAX_EVENTS} events.")

        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top_fns,
            allocation_hotspots=allocs,
            peak_memory_bytes=sum(alloc_bytes.values()) if alloc_bytes else None,
            warnings=warnings,
            metadata={
                "tool": "jfr",
                "events_processed": len(events),
                "execution_samples": sum(exec_hits.values()),
                "allocation_samples": sum(alloc_counts.values()),
                "truncated": truncated,
                "real_tool_verified": self.real_tool_verified,
            },
        )
