"""Valgrind callgrind profiler adapter (L3, Linux/macOS, fixture-tested)."""

from __future__ import annotations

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


class ValgrindCallgrindAdapter(ProfilerAdapter):
    """Adapter for `valgrind --tool=callgrind` parsing `callgrind.out.*` directly in Python."""

    name = "valgrind"
    supported_modes = (ProfileMode.CPU,)
    platforms = ("linux", "macos")
    required_permissions = "standard user (valgrind installed)"
    overhead_disclosure = (
        "Valgrind callgrind uses binary instrumentation with very large overhead "
        "(often 20x or more). Results are NOT comparable to wall-clock timing benchmarks."
    )
    real_tool_verified = True

    def detect(self) -> CapabilityResult:
        exe = find_executable("valgrind")
        if exe is None:
            return CapabilityResult(
                name=self.name,
                category="profiler",
                status=CapabilityStatus.UNAVAILABLE,
                reason="valgrind executable not found on PATH.",
                detail={"implemented": True, "real_tool_verified": self.real_tool_verified},
            )
        return CapabilityResult(
            name=self.name,
            category="profiler",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found valgrind at {exe}.",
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
        _ = (mode, work_dir)
        out_file = artifact_dir / "callgrind.out"
        argv = ("valgrind", "--tool=callgrind", f"--callgrind-out-file={out_file}", *command)
        return ProfilerInvocation(argv=argv, output_files={"callgrind_out": out_file})

    def parse(
        self,
        stdout: str,
        stderr: str,
        output_files: dict[str, Path],
    ) -> ParsedProfileOutput:
        _ = stderr
        out_path = output_files.get("callgrind_out")
        raw_text = (
            out_path.read_text(encoding="utf-8", errors="replace")
            if out_path is not None and out_path.exists()
            else stdout
        )
        costs: Counter[str] = Counter()
        fn_names: dict[str, str] = {}
        current_fn: str | None = None
        in_callee = False

        def _resolve_fn(token: str) -> str:
            if token.startswith("(") and ")" in token:
                sym_id, _, rest = token.partition(")")
                key = sym_id + ")"
                name = rest.strip()
                if name:
                    fn_names[key] = name
                    return name
                return fn_names.get(key, token)
            return token

        for line in raw_text.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            if s.startswith("cfn="):
                _resolve_fn(s[4:].strip())
                in_callee = True
                continue
            if s.startswith("calls="):
                continue
            if s.startswith("fn="):
                current_fn = _resolve_fn(s[3:].strip())
                in_callee = False
                continue
            if in_callee or current_fn is None:
                continue
            parts = s.split()
            if len(parts) >= 2 and parts[-1].isdigit():
                costs[current_fn] += int(parts[-1])

        if not costs:
            return ParsedProfileOutput(
                parse_status=ParseStatus.FAILED,
                warnings=["No callgrind function cost entries parsed."],
            )
        top_fns = [
            TopFunction(name=fn, call_count=ir_cost, self_time_seconds=None)
            for fn, ir_cost in costs.most_common(25)
        ]
        return ParsedProfileOutput(
            parse_status=ParseStatus.PARSED,
            top_functions=top_fns,
            warnings=[self.overhead_disclosure],
            metadata={
                "tool": "valgrind-callgrind",
                "metric": "Ir",
                "real_tool_verified": self.real_tool_verified,
            },
        )
