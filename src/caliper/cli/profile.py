"""`caliper profile` CLI command (L9)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Annotated

import typer

from caliper.analysis import AnalysisFinding, build_analysis_finding
from caliper.benchmarking import DefinitionError, load_definition
from caliper.cli.support import (
    CLI_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
    resolve_project_id,
)
from caliper.detection import inspect_project
from caliper.models import CapabilityStatus, ExitCode
from caliper.profiling import (
    PROFILE_BENCHMARK_WARNING,
    ProfileMode,
    ProfileRecord,
    ProfilerRegistry,
    ProfilerUnavailableError,
    ProfileStatus,
    ProfilingEngine,
    UnsupportedProfileModeError,
)
from caliper.safety import SafetyBlockedError
from caliper.storage import JsonStorage

PROFILE_JSON_SCHEMA = "caliper.profile/1"


def _build_analysis_payload(finding: AnalysisFinding, profile_id: str) -> dict[str, object]:
    return {
        "schema_version": finding.schema_version,
        "profile_id": profile_id,
        "evidence_refs": list(finding.evidence_refs),
        "observed": [{"profile_id": profile_id, "text": t} for t in finding.observed_facts],
        "inference": [{"profile_id": profile_id, "text": t} for t in finding.inferences],
        "hypothesis": [{"profile_id": profile_id, "text": t} for t in finding.hypotheses],
        "recommendation": [{"profile_id": profile_id, "text": t} for t in finding.recommendations],
        "ranked_bottlenecks": [b.model_dump(mode="json") for b in finding.ranked_bottlenecks],
    }


def _render_analysis_markdown(finding: AnalysisFinding, profile_id: str) -> str:
    lines = ["", "## Analysis Findings", ""]
    sections = (
        ("Observed", finding.observed_facts),
        ("Inference", finding.inferences),
        ("Hypothesis", finding.hypotheses),
        ("Recommendation", finding.recommendations),
    )
    for heading, items in sections:
        lines.append(f"### {heading}")
        lines.append("")
        for item in items:
            lines.append(f"- [profile: `{profile_id}`] {item}")
        if not items:
            lines.append(f"- [profile: `{profile_id}`] none")
        lines.append("")
    return "\n".join(lines)


def profile_cmd(
    ctx: typer.Context,
    target: Annotated[
        Path | None, typer.Option("--target", help="File, module, or directory to scope.")
    ] = None,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Existing benchmark definition name.")
    ] = None,
    tool: Annotated[str, typer.Option("--tool", help="Profiler tool name.")] = "cprofile",
    adapter_alias: Annotated[
        str | None, typer.Option("--adapter", help="Alias for --tool.")
    ] = None,
    mode: Annotated[ProfileMode | None, typer.Option("--mode", help="Profiling mode.")] = None,
    timeout: Annotated[
        int | None, typer.Option("--timeout", "--duration", help="Timeout in seconds.")
    ] = None,
    output: Annotated[
        Path | None, typer.Option("--output", help="Output directory for reports.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show plan without executing.")
    ] = False,
    list_tools: Annotated[
        bool, typer.Option("--list-tools", help="List profiler adapters.")
    ] = False,
    capabilities: Annotated[
        bool,
        typer.Option("--capabilities", help="Show detailed profiler adapter capabilities."),
    ] = False,
    latest: Annotated[
        bool, typer.Option("--latest", help="Show the most recent stored profile summary.")
    ] = False,
    for_run: Annotated[
        str | None,
        typer.Option("--for-run", help="Associate this profile with a benchmark run ID."),
    ] = None,
    baseline_run: Annotated[
        str | None, typer.Option("--baseline-run", help="Diff latest profile for this run ID.")
    ] = None,
    candidate_run: Annotated[
        str | None, typer.Option("--candidate-run", help="Diff latest profile for this run ID.")
    ] = None,
    top: Annotated[int, typer.Option("--top", min=1, help="Max rows for `profile diff`.")] = 20,
    min_share_change: Annotated[
        float, typer.Option("--min-share-change", min=0.0, help="Min share delta for diff.")
    ] = 0.0,
    command: Annotated[
        list[str] | None, typer.Argument(help="Explicit command to profile, or `diff A B`.")
    ] = None,
) -> None:
    """Profile CPU, memory, or allocations with original output preserved."""
    state = get_ctx(ctx)
    reg = ProfilerRegistry()

    if adapter_alias is not None:
        if tool != "cprofile" and tool != adapter_alias:
            typer.echo(
                f"Conflicting options: --tool {tool!r} and --adapter {adapter_alias!r}.",
                err=True,
            )
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
        tool = adapter_alias

    if capabilities:
        caps_by_name = {c.name: c for c in reg.capability_summary()}
        entries = [
            {
                "name": ad.name,
                "status": caps_by_name[ad.name].status.value,
                "modes": [m.value for m in ad.supported_modes],
                "platforms": list(ad.platforms),
                "required_permissions": ad.required_permissions,
                "real_tool_verified": ad.real_tool_verified,
                "reason": caps_by_name[ad.name].reason,
            }
            for ad in reg.list_adapters()
        ]
        if json_out:
            emit_json(
                {
                    "schema": PROFILE_JSON_SCHEMA,
                    "command": "profile.capabilities",
                    "adapters": entries,
                }
            )
            return
        for ad in reg.list_adapters():
            modes_s = ",".join(m.value for m in ad.supported_modes)
            plats_s = ",".join(ad.platforms)
            typer.echo(
                f"- {ad.name}: status={caps_by_name[ad.name].status.value} "
                f"modes={modes_s} platforms={plats_s} perms={ad.required_permissions}"
            )
        return

    if list_tools:
        caps = reg.capability_summary()
        if json_out:
            emit_json(
                {
                    "schema": CLI_JSON_SCHEMA,
                    "command": "profile.tools",
                    "tools": [c.model_dump(mode="json") for c in caps],
                }
            )
            return
        for c in caps:
            tag = "Verified" if c.detail.get("real_tool_verified") else "real tool NOT RUN"
            typer.echo(f"- {c.name}: {c.status.value} ({tag}) — {c.reason}")
        return

    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)

    if latest:
        storage = JsonStorage(state.project_root / cfg.storage.directory)
        prof_dir = storage.root / "profiles"
        files = sorted(prof_dir.glob("prof-*.json")) if prof_dir.is_dir() else []
        if not files:
            msg = "No stored profiles found."
            if json_out:
                emit_json({"schema": PROFILE_JSON_SCHEMA, "ok": False, "error": msg})
            else:
                typer.echo(msg, err=True)
            raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))
        latest_recs = [ProfileRecord.model_validate(storage.read_json(p)) for p in files]
        latest_recs.sort(key=lambda r: r.started_at)
        rec = latest_recs[-1]
        rep_md = state.project_root / cfg.reporting.output_directory / f"{rec.id}.md"
        if json_out:
            emit_json(
                {
                    "schema": PROFILE_JSON_SCHEMA,
                    "command": "profile.latest",
                    "profile": rec.model_dump(mode="json"),
                    "report_markdown": str(rep_md) if rep_md.is_file() else None,
                }
            )
            return
        typer.echo(
            f"Latest profile: {rec.id} ({rec.tool}/{rec.mode.value}) status={rec.status.value}"
        )
        if rep_md.is_file():
            typer.echo(f"Report: {rep_md}")
        return
    is_diff_cmd = bool(command and command[0] == "diff") or (
        baseline_run is not None or candidate_run is not None
    )
    if is_diff_cmd:
        from caliper.analysis.profile_diff import diff_profiles

        storage = JsonStorage(state.project_root / cfg.storage.directory)
        prof_dir = storage.root / "profiles"

        def _load_prof(pid: str) -> ProfileRecord:
            pfile = prof_dir / f"{pid}.json"
            if not pfile.is_file():
                typer.echo(f"Profile record not found: {pid!r}.", err=True)
                raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
            return ProfileRecord.model_validate(storage.read_json(pfile))

        def _latest_prof_for_run(rid: str) -> ProfileRecord:
            if prof_dir.is_dir():
                for pfile in reversed(sorted(prof_dir.glob("prof-*.json"))):
                    rec = ProfileRecord.model_validate(storage.read_json(pfile))
                    if rec.related_run_id == rid:
                        return rec
            typer.echo(f"No profile associated with run {rid!r}.", err=True)
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

        if baseline_run is not None and candidate_run is not None:
            prof_a = _latest_prof_for_run(baseline_run)
            prof_b = _latest_prof_for_run(candidate_run)
        elif command and command[0] == "diff" and len(command) >= 3:
            prof_a = _load_prof(command[1])
            prof_b = _load_prof(command[2])
        else:
            typer.echo(
                "Usage: caliper profile diff <prof-a> <prof-b> "
                "or --baseline-run <run-a> --candidate-run <run-b>.",
                err=True,
            )
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

        diff_out = diff_profiles(
            prof_a,
            prof_b,
            top=top,
            min_share_change_pct=min_share_change,
        )
        if json_out:
            emit_json(diff_out)
            return
        typer.echo(f"Profile diff: {prof_a.id} -> {prof_b.id} (mode={prof_a.mode.value})")
        for w in diff_out.get("warnings", []):
            typer.echo(f"  Warning: {w}")
        for row in diff_out.get("rows", [])[:top]:
            typer.echo(
                f"  - {row.get('name')}: {row.get('status')} (delta_share={row.get('delta_share')})"
            )
        return

    resolved_cmd: list[str] | None = list(command) if command else None
    target_label = " ".join(resolved_cmd) if resolved_cmd else None

    if resolved_cmd is None and benchmark is not None:
        def_path = (
            state.project_root
            / cfg.storage.directory
            / "benchmarks"
            / "definitions"
            / f"{benchmark}.yaml"
        )
        try:
            defn = load_definition(def_path)
        except DefinitionError as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
        resolved_cmd = list(defn.command)
        target_label = f"benchmark:{defn.name}"

    if resolved_cmd is None and target is not None:
        t_abs = (state.project_root / target).resolve() if not target.is_absolute() else target
        if t_abs.is_file():
            if t_abs.suffix == ".py":
                resolved_cmd = [sys.executable, str(t_abs)]
            elif t_abs.suffix in {".js", ".mjs", ".cjs"}:
                resolved_cmd = ["node", str(t_abs)]
            elif t_abs.suffix in {".ts", ".mts", ".cts"}:
                from caliper.detection.js_tooling import detect_ts_runner

                ts_info = detect_ts_runner(state.project_root)
                runner_argv = ts_info.get("runner_argv")
                if isinstance(runner_argv, list) and runner_argv:
                    resolved_cmd = [*runner_argv, str(t_abs)]
                else:
                    resolved_cmd = ["node", str(t_abs)]
            target_label = str(target)
        elif t_abs.is_dir():
            rep = inspect_project(t_abs)
            avail = [
                c.name for c in reg.capability_summary() if c.status == CapabilityStatus.AVAILABLE
            ]
            candidates = [
                f.name for r in rep.roots for f in r.findings if f.category.value == "entry_point"
            ]
            ecosystems = [e for r in rep.roots for e in r.ecosystems]
            plan = {
                "schema": PROFILE_JSON_SCHEMA,
                "executed": False,
                "target": str(target),
                "ecosystems": ecosystems,
                "candidate_entry_points": candidates,
                "available_profilers": avail,
                "recommended_mode": "cpu",
                "caveat": PROFILE_BENCHMARK_WARNING,
                "next_step": "Pass an explicit command after `--` or `--benchmark NAME` to run.",
            }
            if json_out:
                emit_json(plan)
            else:
                typer.echo(
                    f"Profile plan for directory {target} (not executed — ambiguous target):"
                )
                typer.echo(f"  Ecosystems: {', '.join(ecosystems) or 'none'}")
                typer.echo(f"  Candidate entry points: {', '.join(candidates) or 'none detected'}")
                typer.echo(f"  Available profilers: {', '.join(avail)}")
                typer.echo(f"  Recommended mode: cpu | Caveat: {PROFILE_BENCHMARK_WARNING}")
            return

    if not resolved_cmd:
        typer.echo("Specify a command, `--benchmark NAME`, or `--target PATH`.", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    if dry_run:
        adapter = reg.get(tool)
        chosen_mode = mode or adapter.supported_modes[0]
        inv = adapter.build_invocation(
            resolved_cmd,
            chosen_mode,
            state.project_root,
            state.project_root / cfg.storage.directory / "cache" / "dry_run",
        )
        if json_out:
            emit_json(
                {
                    "schema": PROFILE_JSON_SCHEMA,
                    "dry_run": True,
                    "tool": tool,
                    "mode": chosen_mode.value,
                    "argv": list(inv.argv),
                    "overhead_disclosure": adapter.overhead_disclosure,
                }
            )
        else:
            typer.echo(f"[dry-run] tool={tool} mode={chosen_mode.value} argv={list(inv.argv)}")
            typer.echo(f"Overhead: {adapter.overhead_disclosure}")
        return

    engine = ProfilingEngine(state.project_root, cfg, registry=reg)
    project_id = resolve_project_id(state.project_root, cfg)
    try:
        record, md_path, json_path = engine.run_profile(
            resolved_cmd,
            project_id=project_id,
            tool=tool,
            mode=mode,
            target_label=target_label,
            timeout_seconds=timeout,
            output_dir=output,
            related_run_id=for_run,
            related_benchmark=benchmark,
        )
    except UnsupportedProfileModeError as exc:
        if json_out:
            emit_json({"schema": PROFILE_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    except ProfilerUnavailableError as exc:
        if json_out:
            emit_json({"schema": PROFILE_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE)) from exc
    except SafetyBlockedError as exc:
        if json_out:
            emit_json({"schema": PROFILE_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED)) from exc

    finding = build_analysis_finding(record)
    analysis_payload = _build_analysis_payload(finding, record.id)
    md_text = md_path.read_text(encoding="utf-8")
    md_path.write_text(
        md_text + _render_analysis_markdown(finding, record.id),
        encoding="utf-8",
        newline="\n",
    )
    report_payload = record.model_dump(mode="json")
    report_payload["analysis"] = analysis_payload
    JsonStorage(state.project_root / cfg.storage.directory).write_json_atomic(
        json_path, report_payload
    )

    if json_out:
        emit_json(
            {
                "schema": PROFILE_JSON_SCHEMA,
                "ok": record.status == ProfileStatus.COMPLETED,
                "profile": record.model_dump(mode="json"),
                "analysis": analysis_payload,
                "report_markdown": str(md_path),
                "report_json": str(json_path),
            }
        )
    elif not state.quiet:
        typer.echo(
            f"Profile {record.id} ({record.tool}/{record.mode.value}): status={record.status.value}"
        )
        typer.echo(f"Overhead: {record.overhead_disclosure}")
        typer.echo(f"Report: {md_path}")

    if record.status != ProfileStatus.COMPLETED:
        raise typer.Exit(code=int(ExitCode.EXECUTION_FAILURE))
