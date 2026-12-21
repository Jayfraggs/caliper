"""`caliper mcp serve` stdio MCP server (optional `caliper-perf[mcp]` extra, D-31, D-34)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import typer

from caliper.cli.support import (
    get_ctx,
    load_project_config_or_exit,
)
from caliper.config import CaliperConfig
from caliper.execution import CommandRunner
from caliper.history import query_baselines, query_experiments, query_profiles, query_regressions
from caliper.models import ExitCode
from caliper.storage import JsonStorage

mcp_app = typer.Typer(
    name="mcp",
    help="Run the optional stdio Model Context Protocol (MCP) server.",
    no_args_is_help=True,
)

_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_ALLOWED_HISTORY_SUBS = frozenset(
    {"runs", "baselines", "experiments", "profiles", "regressions", "events", "trends"}
)
_ALLOWED_REPORT_KINDS = frozenset({"run", "comparison", "experiment", "profile", "summary"})
_ALLOWED_DECISIONS = frozenset({"keep", "revert", "revise", "inconclusive", "rejected", "blocked"})
_EXIT_MEANINGS: dict[int, str] = {int(c): c.name for c in ExitCode}

# Explicit static list used by safety enumeration tests without importing the optional SDK.
READ_ONLY_TOOLS = (
    "caliper_status",
    "caliper_inspect",
    "caliper_list_benchmarks",
    "caliper_list_runs",
    "caliper_show_run",
    "caliper_compare",
    "caliper_regression",
    "caliper_history",
    "caliper_report",
    "caliper_validate",
    "caliper_doctor",
)
EXECUTION_TOOLS = (
    "caliper_run_benchmark",
    "caliper_profile",
)
LIFECYCLE_TOOLS = (
    "caliper_experiment_start",
    "caliper_experiment_status",
    "caliper_experiment_hypothesis",
    "caliper_experiment_propose",
    "caliper_experiment_record_change",
    "caliper_experiment_check",
    "caliper_experiment_candidate",
    "caliper_experiment_compare",
    "caliper_experiment_decide",
    "caliper_experiment_abort",
)
ALL_REGISTERED_TOOLS = READ_ONLY_TOOLS + EXECUTION_TOOLS + LIFECYCLE_TOOLS


def validate_safe_token(value: str, label: str = "value") -> str:
    """Reject empty, oversized, path-traversal, or option-like strings."""
    if not value or len(value) > 128:
        raise ValueError(f"Invalid {label}: length must be 1..128 characters.")
    if ".." in value or "/" in value or "\\" in value:
        raise ValueError(f"Invalid {label} {value!r}: path separators and '..' are not allowed.")
    if not _SAFE_TOKEN_RE.fullmatch(value):
        raise ValueError(f"Invalid {label} {value!r}: must match {_SAFE_TOKEN_RE.pattern}.")
    return value


def _truncate_text(text: str, max_bytes: int, pointer: str) -> dict[str, Any]:
    raw = text.encode("utf-8", errors="replace")
    if len(raw) <= max_bytes:
        try:
            return {"data": json.loads(text), "truncated": False}
        except json.JSONDecodeError:
            return {"text": text, "truncated": False}
    clipped = raw[:max_bytes].decode("utf-8", errors="ignore")
    return {
        "truncated": True,
        "original_bytes": len(raw),
        "max_output_bytes": max_bytes,
        "pointer": pointer,
        "preview": clipped,
    }


def _approval_required(action: str, human_command: str, reason: str) -> str:
    return json.dumps(
        {
            "ok": False,
            "status": "approval_required",
            "action": action,
            "reason": reason,
            "human_command": human_command,
            "note": "MCP agents cannot approve, deny, or bypass safety gates (D-34).",
        },
        indent=2,
    )


def _run_cli(
    project_root: Path,
    cfg: CaliperConfig,
    args: list[str],
) -> str:
    runner = CommandRunner(
        project_root,
        default_timeout_seconds=float(cfg.mcp.tool_timeout_seconds),
        max_output_bytes=cfg.mcp.max_output_bytes * 2,
    )
    argv = [sys.executable, "-m", "caliper", "--project", str(project_root), *args]
    res = runner.run(argv, cwd=project_root, timeout_seconds=float(cfg.mcp.tool_timeout_seconds))
    pointer = f"caliper {' '.join(args[:2])}"
    payload = _truncate_text(
        res.stdout.strip() or res.stderr.strip(), cfg.mcp.max_output_bytes, pointer
    )
    if res.exit_code != 0:
        code = int(res.exit_code if res.exit_code is not None else ExitCode.GENERAL_FAILURE)
        payload["error"] = {
            "exit_code": code,
            "meaning": _EXIT_MEANINGS.get(code, "UNKNOWN"),
            "hint": res.stderr.strip()[:400] or f"Run `{pointer}` locally to inspect details.",
        }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def _status_dict(project_root: Path, cfg: CaliperConfig) -> dict[str, Any]:
    storage = JsonStorage(project_root / cfg.storage.directory)
    runs_dir = storage.root / "benchmarks" / "summaries"
    run_count = len(list(runs_dir.glob("*.json"))) if runs_dir.is_dir() else 0
    return {
        "project_root": str(project_root),
        "config_schema": cfg.schema_version,
        "runs": run_count,
        "baselines": len(query_baselines(storage)),
        "profiles": len(query_profiles(storage, limit=0)),
        "regressions": len(query_regressions(storage, limit=0)),
        "experiments": len(query_experiments(storage, limit=0)),
        "mcp_execution": {
            "allow_run": cfg.mcp.allow_run,
            "allow_profile": cfg.mcp.allow_profile,
        },
    }


def build_mcp_server(project_root: Path, cfg: CaliperConfig | None = None) -> Any:
    """Create a project-bound MCPServer instance (imports `mcp` lazily)."""
    try:
        from mcp.server import MCPServer  # type: ignore[import-not-found]
        from mcp.types import ToolAnnotations  # type: ignore[import-not-found]
    except ImportError as exc:
        raise ImportError(
            "The optional 'mcp' extra is not installed. "
            "Install it with: pip install 'caliper-perf[mcp]'"
        ) from exc

    resolved_root = project_root.resolve()
    active_cfg = cfg or CaliperConfig()
    ro = ToolAnnotations(read_only_hint=True, open_world_hint=False)
    rw = ToolAnnotations(read_only_hint=False, open_world_hint=False)

    mcp: Any = MCPServer(
        "Caliper",
        instructions=(
            "Caliper performance engineering toolkit bound to one project root. "
            "Agents cannot approve, deny, or edit config/budgets/baselines/history (D-34)."
        ),
    )

    def _add_resource(uri: str, fn: Any) -> None:
        mcp.resource(uri)(fn)

    def _add_tool(fn: Any, annotations: Any) -> None:
        mcp.tool(annotations=annotations)(fn)

    def status_resource() -> str:
        """Current project store summary as JSON."""
        return json.dumps(_status_dict(resolved_root, active_cfg), indent=2)

    def baselines_resource() -> str:
        """Stored baselines as JSON."""
        storage = JsonStorage(resolved_root / active_cfg.storage.directory)
        return json.dumps(query_baselines(storage), indent=2)

    def budgets_resource() -> str:
        """Raw `.caliper/budgets.yaml` contents if present."""
        bp = resolved_root / active_cfg.storage.directory / "budgets.yaml"
        return bp.read_text(encoding="utf-8") if bp.is_file() else "{}"

    def compatibility_resource() -> str:
        """Caliper MCP compatibility summary."""
        return json.dumps(
            {
                "config_schema": active_cfg.schema_version,
                "mcp_transport": "stdio",
                "approval_tools_exposed": False,
                "tools": list(ALL_REGISTERED_TOOLS),
            },
            indent=2,
        )

    _add_resource("caliper://status", status_resource)
    _add_resource("caliper://baselines", baselines_resource)
    _add_resource("caliper://budgets", budgets_resource)
    _add_resource("caliper://compatibility", compatibility_resource)

    def caliper_status() -> str:
        """Summarize project store counts and MCP execution gating."""
        return json.dumps(_status_dict(resolved_root, active_cfg), indent=2)

    def caliper_inspect(deep: bool = False) -> str:
        """Statically inspect the bound project without executing code."""
        args = ["inspect", "--json"]
        if deep:
            args.append("--deep")
        return _run_cli(resolved_root, active_cfg, args)

    def caliper_list_benchmarks() -> str:
        """List benchmark definitions in the bound project."""
        return _run_cli(resolved_root, active_cfg, ["benchmark", "--list", "--json"])

    def caliper_list_runs() -> str:
        """List stored benchmark runs."""
        return _run_cli(resolved_root, active_cfg, ["benchmark", "runs", "--json"])

    def caliper_show_run(run_id: str) -> str:
        """Show summary for a stored benchmark run ID."""
        rid = validate_safe_token(run_id, "run_id")
        return _run_cli(resolved_root, active_cfg, ["benchmark", "show", rid, "--json"])

    def caliper_compare(baseline: str, candidate: str, benchmark: str | None = None) -> str:
        """Compare stored runs/labels without saving (read-only)."""
        args = [
            "compare",
            "--baseline",
            validate_safe_token(baseline, "baseline"),
            "--candidate",
            validate_safe_token(candidate, "candidate"),
            "--no-save",
            "--json",
        ]
        if benchmark is not None:
            args.extend(["--benchmark", validate_safe_token(benchmark, "benchmark")])
        return _run_cli(resolved_root, active_cfg, args)

    def caliper_regression(benchmark: str | None = None) -> str:
        """Evaluate stored runs against baselines (never runs benchmarks, no-save)."""
        args = ["regression", "--no-save", "--json"]
        if benchmark is not None:
            args.extend(["--benchmark", validate_safe_token(benchmark, "benchmark")])
        return _run_cli(resolved_root, active_cfg, args)

    def caliper_history(subcommand: str = "runs", limit: int = 20) -> str:
        """Query history (runs, baselines, experiments, profiles, regressions, events, trends)."""
        sub = validate_safe_token(subcommand, "subcommand")
        if sub not in _ALLOWED_HISTORY_SUBS:
            raise ValueError(f"Unsupported history subcommand {sub!r}.")
        capped = max(1, min(int(limit), 200))
        args = ["history", sub, "--json"]
        if sub in {"runs", "experiments", "profiles", "regressions", "events"}:
            args.extend(["--limit", str(capped)])
        return _run_cli(resolved_root, active_cfg, args)

    def caliper_report(kind: str = "summary", target_id: str | None = None) -> str:
        """Generate a deterministic report from stored data."""
        rk = validate_safe_token(kind, "kind")
        if rk not in _ALLOWED_REPORT_KINDS:
            raise ValueError(f"Unsupported report kind {rk!r}.")
        args = ["report", "--kind", rk, "--json"]
        if target_id is not None:
            args.extend(["--id", validate_safe_token(target_id, "target_id")])
        return _run_cli(resolved_root, active_cfg, args)

    def caliper_validate() -> str:
        """Validate config and stored records."""
        return _run_cli(resolved_root, active_cfg, ["validate", "--json"])

    def caliper_doctor() -> str:
        """Run environment and capability diagnostics."""
        return _run_cli(resolved_root, active_cfg, ["doctor", "--json"])

    def caliper_run_benchmark(name: str) -> str:
        """Run a defined benchmark (disabled unless mcp.allow_run=true)."""
        bname = validate_safe_token(name, "name")
        if not active_cfg.mcp.allow_run:
            return _approval_required(
                "run_benchmark",
                f"caliper --project {resolved_root} benchmark --name {bname}",
                "mcp.allow_run is false by default.",
            )
        return _run_cli(resolved_root, active_cfg, ["benchmark", "--name", bname, "--json"])

    def caliper_profile(benchmark: str, tool: str = "cprofile") -> str:
        """Profile a defined benchmark (disabled unless mcp.allow_profile=true)."""
        bname = validate_safe_token(benchmark, "benchmark")
        tname = validate_safe_token(tool, "tool")
        if not active_cfg.mcp.allow_profile:
            return _approval_required(
                "profile",
                f"caliper --project {resolved_root} profile --benchmark {bname} --tool {tname}",
                "mcp.allow_profile is false by default.",
            )
        return _run_cli(
            resolved_root,
            active_cfg,
            ["profile", "--benchmark", bname, "--tool", tname, "--json"],
        )

    def caliper_experiment_start(benchmark: str, title: str) -> str:
        """Start a tracked optimisation experiment."""
        return _run_cli(
            resolved_root,
            active_cfg,
            [
                "optimise",
                "start",
                "--benchmark",
                validate_safe_token(benchmark, "benchmark"),
                "--title",
                title[:120],
                "--json",
            ],
        )

    def caliper_experiment_status(experiment_id: str | None = None) -> str:
        """List experiments or show one experiment by ID."""
        if experiment_id is not None:
            eid = validate_safe_token(experiment_id, "experiment_id")
            return _run_cli(resolved_root, active_cfg, ["optimise", "show", eid, "--json"])
        return _run_cli(resolved_root, active_cfg, ["optimise", "list", "--json"])

    def caliper_experiment_hypothesis(experiment_id: str, hypothesis: str) -> str:
        """Record a hypothesis for an experiment."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(
            resolved_root,
            active_cfg,
            ["optimise", "hypothesis", eid, "--text", hypothesis[:500], "--json"],
        )

    def caliper_experiment_propose(experiment_id: str, summary: str) -> str:
        """Propose a change for an experiment (requires human approval before AMBER/RED)."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(
            resolved_root,
            active_cfg,
            ["optimise", "propose", eid, "--summary", summary[:500], "--json"],
        )

    def caliper_experiment_record_change(experiment_id: str, summary: str) -> str:
        """Record an already-applied change description on an experiment."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(
            resolved_root,
            active_cfg,
            ["optimise", "record-change", eid, "--summary", summary[:500], "--json"],
        )

    def caliper_experiment_check(experiment_id: str) -> str:
        """Run correctness checks for an experiment."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(resolved_root, active_cfg, ["optimise", "check", eid, "--json"])

    def caliper_experiment_candidate(experiment_id: str) -> str:
        """Measure candidate benchmark for an experiment."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(resolved_root, active_cfg, ["optimise", "candidate", eid, "--json"])

    def caliper_experiment_compare(experiment_id: str) -> str:
        """Compare candidate against baseline for an experiment."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(resolved_root, active_cfg, ["optimise", "compare", eid, "--json"])

    def caliper_experiment_decide(experiment_id: str, decision: str) -> str:
        """Record final decision (keep|revert|revise|inconclusive|rejected|blocked)."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        dec = validate_safe_token(decision, "decision").lower()
        if dec not in _ALLOWED_DECISIONS:
            raise ValueError(f"Invalid decision {dec!r}.")
        return _run_cli(
            resolved_root, active_cfg, ["optimise", "decide", eid, "--decision", dec, "--json"]
        )

    def caliper_experiment_abort(experiment_id: str, reason: str = "aborted via MCP") -> str:
        """Abort an experiment and record the reason."""
        eid = validate_safe_token(experiment_id, "experiment_id")
        return _run_cli(
            resolved_root,
            active_cfg,
            ["optimise", "abort", eid, "--reason", reason[:300], "--json"],
        )

    for fn in (
        caliper_status,
        caliper_inspect,
        caliper_list_benchmarks,
        caliper_list_runs,
        caliper_show_run,
        caliper_compare,
        caliper_regression,
        caliper_history,
        caliper_report,
        caliper_validate,
        caliper_doctor,
        caliper_experiment_status,
    ):
        _add_tool(fn, ro)
    for rw_fn in (
        caliper_run_benchmark,
        caliper_profile,
        caliper_experiment_start,
        caliper_experiment_hypothesis,
        caliper_experiment_propose,
        caliper_experiment_record_change,
        caliper_experiment_check,
        caliper_experiment_candidate,
        caliper_experiment_compare,
        caliper_experiment_decide,
        caliper_experiment_abort,
    ):
        _add_tool(rw_fn, rw)

    return mcp


@mcp_app.command("serve")
def mcp_serve_cmd(ctx: typer.Context) -> None:
    """Start the Caliper MCP server over stdio (bound to --project)."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root)
    try:
        server = build_mcp_server(state.project_root, cfg)
    except ImportError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE)) from exc
    server.run()
