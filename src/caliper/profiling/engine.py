"""Profiling engine, raw output preservation, and report rendering (L6, P5)."""

from __future__ import annotations

import hashlib
import shutil
import time
from collections.abc import Sequence
from pathlib import Path

from caliper.config import CaliperConfig
from caliper.environment import capture_environment_record
from caliper.execution import CommandRunner, ExecutionClassification
from caliper.models import CapabilityStatus
from caliper.profiling.adapters import ProfilerRegistry
from caliper.profiling.models import (
    ParseStatus,
    ProfileMode,
    ProfileRecord,
    ProfileStatus,
)
from caliper.safety import ActionKind, SafetyAction, SafetyPolicy
from caliper.storage import JsonStorage
from caliper.utils import generate_id, utc_now

PROFILE_BENCHMARK_WARNING = (
    "Profile timings are instrumented and are not comparable to benchmark timings."
)


class ProfilerUnavailableError(Exception):
    """Raised when the requested profiler is unavailable or unsupported (exit 8)."""


class UnsupportedProfileModeError(Exception):
    """Raised when an available profiler does not support the requested mode (exit 2)."""


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def render_profile_markdown(record: ProfileRecord) -> str:
    lines = [
        f"# Profile Report: `{record.id}`",
        "",
        f"> **Notice:** {PROFILE_BENCHMARK_WARNING}",
        "",
        f"- **Tool:** `{record.tool}` ({record.tool_version or 'unknown'})",
        f"- **Mode:** `{record.mode.value}`",
        f"- **Target:** `{record.target}`",
        f"- **Status:** `{record.status.value}` (parse: `{record.parse_status.value}`)",
        f"- **Duration:** `{record.duration_seconds:.3f}s`",
        f"- **Overhead disclosure:** {record.overhead_disclosure}",
        "",
    ]
    if record.original_output:
        lines.append("## Preserved Original Output")
        lines.append("")
        for p in record.original_output:
            lines.append(f"- `{p}` (sha256: `{record.original_hashes.get(p, 'unknown')}`)")
        lines.append("")

    if record.top_functions:
        lines.extend(
            [
                "## Top Functions",
                "",
                "| Function | Self (s) | Cumulative (s) | Calls | Location |",
                "|---|---:|---:|---:|---|",
            ]
        )
        for fn in record.top_functions[:15]:
            st = f"{fn.self_time_seconds:.6f}" if fn.self_time_seconds is not None else "—"
            ct = (
                f"{fn.cumulative_time_seconds:.6f}"
                if fn.cumulative_time_seconds is not None
                else "—"
            )
            cc = str(fn.call_count) if fn.call_count is not None else "—"
            lines.append(f"| `{fn.name}` | {st} | {ct} | {cc} | `{fn.location or ''}` |")
        lines.append("")

    if record.allocation_hotspots:
        lines.extend(
            [
                "## Allocation Hotspots",
                "",
                f"- **Peak traced memory:** `{record.peak_memory_bytes}` bytes",
                "",
                "| Location | Size (bytes) | Count |",
                "|---|---:|---:|",
            ]
        )
        for ah in record.allocation_hotspots[:15]:
            lines.append(f"| `{ah.location}` | {ah.size_bytes} | {ah.count} |")
        lines.append("")

    if record.warnings:
        lines.append("## Warnings")
        lines.append("")
        for w in record.warnings:
            lines.append(f"- {w}")
        lines.append("")

    return "\n".join(lines)


class ProfilingEngine:
    """Orchestrates profiler execution, raw preservation, and report generation."""

    def __init__(
        self,
        project_root: Path,
        config: CaliperConfig,
        *,
        registry: ProfilerRegistry | None = None,
    ) -> None:
        self.project_root = project_root.resolve()
        self.config = config
        self.registry = registry or ProfilerRegistry()
        self.caliper_dir = self.project_root / config.storage.directory
        self.storage = JsonStorage(self.caliper_dir)

    def run_profile(
        self,
        command: Sequence[str],
        *,
        project_id: str,
        tool: str = "cprofile",
        mode: ProfileMode | None = None,
        target_label: str | None = None,
        timeout_seconds: int | None = None,
        output_dir: Path | None = None,
        related_run_id: str | None = None,
        related_benchmark: str | None = None,
    ) -> tuple[ProfileRecord, Path, Path]:
        self.storage.ensure_layout()
        try:
            adapter = self.registry.get(tool)
        except KeyError as exc:
            raise ProfilerUnavailableError(f"Unknown profiler adapter: {tool!r}") from exc
        cap = adapter.detect()
        if cap.status != CapabilityStatus.AVAILABLE:
            raise ProfilerUnavailableError(f"Profiler {tool!r} is {cap.status.value}: {cap.reason}")

        chosen_mode = mode or adapter.supported_modes[0]
        compat = adapter.validate_compatibility(chosen_mode)
        if compat is not None:
            supported = ", ".join(m.value for m in adapter.supported_modes)
            raise UnsupportedProfileModeError(
                f"{compat.reason} Supported modes for {tool!r}: {supported}."
            )

        safety = SafetyPolicy(
            self.config.safety,
            storage=self.storage,
            history_path=self.caliper_dir / "history" / "events.jsonl",
        )
        safety.enforce(
            SafetyAction(
                kind=ActionKind.RUN_COMMAND,
                target=command[0],
                detail=" ".join(command),
            ),
            interactive=False,
        )

        profile_id = generate_id("prof")
        raw_dest_dir = self.caliper_dir / "profiles" / "raw" / profile_id
        raw_dest_dir.mkdir(parents=True, exist_ok=True)
        artifact_dir = self.caliper_dir / "cache" / f"prof_art_{profile_id}"
        artifact_dir.mkdir(parents=True, exist_ok=True)

        timeout_sec = float(timeout_seconds or self.config.profiling.timeout_seconds)
        env_rec = capture_environment_record(
            self.project_root,
            tool_versions={tool: cap.version} if cap.version else {},
        )
        runner = CommandRunner(
            self.project_root, approval_policy=safety, default_timeout_seconds=timeout_sec
        )

        inv = adapter.build_invocation(command, chosen_mode, self.project_root, artifact_dir)
        for staged_path, content in inv.staged_files.items():
            staged_path.parent.mkdir(parents=True, exist_ok=True)
            staged_path.write_text(content, encoding="utf-8", newline="\n")

        started_at = utc_now()
        t0 = time.monotonic()
        res = runner.run(
            inv.argv,
            cwd=self.project_root,
            timeout_seconds=timeout_sec,
            env_overrides=inv.env or None,
        )
        output_files = dict(inv.output_files)
        post_warnings: list[str] = []
        if res.classification == ExecutionClassification.OK and inv.post_commands:
            for step in inv.post_commands:
                post_res = runner.run(
                    step.argv,
                    cwd=self.project_root,
                    timeout_seconds=timeout_sec,
                    env_overrides=inv.env or None,
                )
                if post_res.classification == ExecutionClassification.OK:
                    if step.stdout_path is not None:
                        step.stdout_path.parent.mkdir(parents=True, exist_ok=True)
                        step.stdout_path.write_text(post_res.stdout, encoding="utf-8", newline="\n")
                        output_files[step.output_key] = step.stdout_path
                elif post_res.stderr.strip():
                    post_warnings.append(
                        f"Post-process step {step.output_key!r} failed: "
                        f"{post_res.stderr.strip()[-300:]}"
                    )
        duration = time.monotonic() - t0
        ended_at = utc_now()

        parsed = adapter.parse(res.stdout, res.stderr, output_files)
        warnings = list(post_warnings) + list(parsed.warnings)
        if res.classification == ExecutionClassification.TIMED_OUT:
            status = ProfileStatus.TIMED_OUT
        elif res.classification == ExecutionClassification.CANCELLED:
            status = ProfileStatus.INTERRUPTED
        elif res.classification == ExecutionClassification.PERMISSION_DENIED or parsed.metadata.get(
            "permission_error"
        ):
            status = ProfileStatus.EXECUTION_FAILED
        elif res.classification != ExecutionClassification.OK:
            status = ProfileStatus.FAILED
            if res.stderr.strip():
                warnings.append(res.stderr.strip()[-400:])
        else:
            status = ProfileStatus.COMPLETED

        # Preserve original output files byte-for-byte
        preserved_paths: list[str] = []
        preserved_hashes: dict[str, str] = {}
        for _, out_path in sorted(output_files.items()):
            if out_path.is_file():
                dst = raw_dest_dir / out_path.name
                shutil.copy2(out_path, dst)
                rel = dst.relative_to(self.caliper_dir).as_posix()
                preserved_paths.append(rel)
                preserved_hashes[rel] = _sha256_file(dst)
            elif out_path.is_dir():
                for child in sorted(out_path.iterdir()):
                    if child.is_file():
                        dst = raw_dest_dir / child.name
                        shutil.copy2(child, dst)
                        rel = dst.relative_to(self.caliper_dir).as_posix()
                        preserved_paths.append(rel)
                        preserved_hashes[rel] = _sha256_file(dst)

        shutil.rmtree(artifact_dir, ignore_errors=True)

        record = ProfileRecord(
            id=profile_id,
            project_id=project_id,
            tool=tool,
            tool_version=cap.version,
            mode=chosen_mode,
            target=target_label or " ".join(command),
            environment_id=env_rec.id,
            started_at=started_at,
            ended_at=ended_at,
            duration_seconds=duration,
            status=status,
            overhead_disclosure=f"{adapter.overhead_disclosure} {PROFILE_BENCHMARK_WARNING}",
            original_output=preserved_paths,
            original_hashes=preserved_hashes,
            parse_status=parsed.parse_status
            if preserved_paths or parsed.top_functions or parsed.allocation_hotspots
            else ParseStatus.FAILED,
            top_functions=parsed.top_functions,
            call_tree=parsed.call_tree,
            allocation_hotspots=parsed.allocation_hotspots,
            peak_memory_bytes=parsed.peak_memory_bytes,
            flamegraph_refs=parsed.flamegraph_refs,
            warnings=warnings,
            metadata=parsed.metadata,
            related_run_id=related_run_id,
            related_benchmark=related_benchmark,
        )

        rec_path = self.caliper_dir / "profiles" / f"{profile_id}.json"
        self.storage.create_exclusive_json(rec_path, record.model_dump(mode="json"))

        rep_dir = output_dir.resolve() if output_dir else (self.caliper_dir / "reports")
        rep_dir.mkdir(parents=True, exist_ok=True)
        md_path = rep_dir / f"{profile_id}.md"
        json_path = rep_dir / f"{profile_id}.json"
        md_path.write_text(render_profile_markdown(record), encoding="utf-8", newline="\n")
        self.storage.write_json_atomic(json_path, record.model_dump(mode="json"))
        return record, md_path, json_path
