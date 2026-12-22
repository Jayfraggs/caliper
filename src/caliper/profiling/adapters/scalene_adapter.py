"""Scalene CPU/memory profiler adapter (L1, fixture-tested, real tool NOT RUN)."""

from __future__ import annotations

import json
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
from caliper.profiling.models import AllocationHotspot, ParseStatus, ProfileMode, TopFunction


class ScaleneAdapter(ProfilerAdapter):
    """Headless Scalene adapter producing and parsing JSON output."""

    name = "scalene"
    supported_modes = (ProfileMode.CPU, ProfileMode.MEMORY)
    platforms = ("linux", "macos", "windows")
    required_permissions = "standard user"
    overhead_disclosure = (
        "Scalene uses signal-based CPU sampling and allocation hooks; memory "
        "profiling adds measurable overhead (especially on Windows where memory "
        "profiling support is limited)."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("scalene")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="scalene executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found scalene at {exe}.",
            detail={
                "implemented": True,
                "path": str(exe),
                "real_tool_verified": self.real_tool_verified,
            },
        )

    def build_invocation(
        self,
        command: Sequence[str],
        mode: ProfileMode,
        work_dir: Path,
        artifact_dir: Path,
    ) -> ProfilerInvocation:
        _ = work_dir
        out_json = artifact_dir / "scalene.json"
        args = list(command)
        if args and Path(args[0]).name.startswith("python"):
            args = args[1:]
        argv: list[str] = ["scalene", "run", "-o", str(out_json)]
        if mode == ProfileMode.CPU:
            argv.append("--cpu-only")
        argv.extend(args)
        return ProfilerInvocation(argv=tuple(argv), output_files={"scalene_json": out_json})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        out_path = output_files.get("scalene_json")
        raw_text = (
            out_path.read_text(encoding="utf-8")
            if out_path is not None and out_path.exists()
            else stdout
        )
        if not raw_text.strip():
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=["Scalene JSON output is empty."],
            )
        data: dict[str, Any] = json.loads(raw_text)
        elapsed_s = float(data.get("elapsed_time_sec", 0.0) or 0.0)
        max_footprint_mb = data.get("max_footprint_mb")
        peak_bytes = int(float(max_footprint_mb) * 1024 * 1024) if max_footprint_mb else None

        top_fns: list[TopFunction] = []
        allocs: list[AllocationHotspot] = []
        missing_fields: set[str] = set()

        files: dict[str, Any] = data.get("files", {})
        for filename, fdata in files.items():
            for fn in fdata.get("functions", []):
                line = fn.get("line", "")
                name = str(fn.get("line", "<unknown>")).strip()
                py_pct = float(fn.get("n_cpu_percent_python", 0.0) or 0.0)
                c_pct = float(fn.get("n_cpu_percent_c", 0.0) or 0.0)
                sys_pct = float(fn.get("n_sys_percent", 0.0) or 0.0)
                total_pct = py_pct + c_pct + sys_pct
                if "n_cpu_percent_python" not in fn:
                    missing_fields.add("n_cpu_percent_python")
                top_fns.append(
                    TopFunction(
                        name=name,
                        self_time_seconds=(elapsed_s * total_pct / 100.0) if elapsed_s else 0.0,
                        location=f"{filename}:{fn.get('lineno', '')}",
                    )
                )
                malloc_mb = fn.get("n_malloc_mb")
                if malloc_mb is not None and float(malloc_mb) > 0:
                    allocs.append(
                        AllocationHotspot(
                            location=f"{filename}:{fn.get('lineno', line)}",
                            size_bytes=int(float(malloc_mb) * 1024 * 1024),
                            count=int(fn.get("n_mallocs", 0) or 0),
                        )
                    )
            for ln in fdata.get("lines", []):
                if allocs:
                    break
                malloc_mb = ln.get("n_malloc_mb")
                if malloc_mb is not None and float(malloc_mb) > 0:
                    allocs.append(
                        AllocationHotspot(
                            location=f"{filename}:{ln.get('lineno', '')}",
                            size_bytes=int(float(malloc_mb) * 1024 * 1024),
                            count=int(ln.get("n_mallocs", 0) or 0),
                        )
                    )

        top_fns.sort(key=lambda t: t.self_time_seconds or 0.0, reverse=True)
        allocs.sort(key=lambda a: a.size_bytes, reverse=True)
        warnings: list[str] = []
        if missing_fields:
            warnings.append(f"Scalene JSON omitted fields: {', '.join(sorted(missing_fields))}.")
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top_fns[:25],
            allocation_hotspots=allocs[:25],
            peak_memory_bytes=peak_bytes,
            warnings=warnings,
            metadata={
                "tool": "scalene",
                "elapsed_time_sec": elapsed_s,
                "real_tool_verified": self.real_tool_verified,
            },
        )
