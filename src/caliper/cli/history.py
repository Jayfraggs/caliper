"""`caliper history` CLI sub-app (L9)."""

from __future__ import annotations

from typing import Annotated

import typer

from caliper.benchmarking import BenchmarkStatus
from caliper.cli.support import (
    HISTORY_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
)
from caliper.history import (
    HISTORICAL_EVIDENCE_LABEL,
    execute_prune,
    plan_prune,
    query_baselines,
    query_env_diff,
    query_events,
    query_experiments,
    query_profiles,
    query_regressions,
    query_runs,
    query_runs_indexed,
    query_trends,
    rebuild_index,
)
from caliper.models import ExitCode
from caliper.safety import SafetyBlockedError
from caliper.storage import JsonStorage, StorageError

history_app = typer.Typer(
    name="history",
    help="Query canonical performance history, trends, retention, and SQLite index.",
    no_args_is_help=True,
)


@history_app.command("runs")
def history_runs_cmd(
    ctx: typer.Context,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Filter by benchmark name.")
    ] = None,
    status: Annotated[str | None, typer.Option("--status", help="Filter by run status.")] = None,
    limit: Annotated[int, typer.Option("--limit", help="Maximum rows to return.")] = 50,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List recent benchmark runs."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)

    if cfg.storage.sqlite_index:
        runs_data = query_runs_indexed(storage, benchmark=benchmark, status=status, limit=limit)
    else:
        st = BenchmarkStatus(status) if status is not None else None
        runs_data = [
            r.model_dump(mode="json")
            for r in query_runs(storage, benchmark=benchmark, status=st, limit=limit)
        ]

    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.runs",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "runs": runs_data,
            }
        )
        return
    typer.echo(f"Runs ({HISTORICAL_EVIDENCE_LABEL}): {len(runs_data)}")
    for r in runs_data:
        typer.echo(
            f"  - {r['id']} ({r['definition_name']}): "
            f"status={r['status']} env={r['environment_id']}"
        )


@history_app.command("baselines")
def history_baselines_cmd(
    ctx: typer.Context,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Filter by benchmark name.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List current and superseded baselines."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    items = query_baselines(storage, benchmark=benchmark)
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.baselines",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "baselines": items,
            }
        )
        return
    for b in items:
        cur = " [CURRENT]" if b.get("is_current") else ""
        typer.echo(f"  - {b['id']} ({b['benchmark_name']}): run={b['benchmark_id']}{cur}")


@history_app.command("experiments")
def history_experiments_cmd(
    ctx: typer.Context,
    status: Annotated[
        str | None, typer.Option("--status", help="Filter by experiment state.")
    ] = None,
    decision: Annotated[str | None, typer.Option("--decision", help="Filter by decision.")] = None,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Filter by benchmark.")
    ] = None,
    limit: Annotated[int, typer.Option("--limit", help="Maximum rows.")] = 50,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List recorded experiments."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    items = query_experiments(
        storage, state=status, decision=decision, benchmark=benchmark, limit=limit
    )
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.experiments",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "experiments": items,
            }
        )
        return
    for e in items:
        typer.echo(
            f"  - {e['id']} ({e['benchmark_name']}): "
            f"state={e['state']} decision={e.get('decision')}"
        )


@history_app.command("profiles")
def history_profiles_cmd(
    ctx: typer.Context,
    limit: Annotated[int, typer.Option("--limit", help="Maximum rows.")] = 50,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List recorded profiles."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    items = [p.model_dump(mode="json") for p in query_profiles(storage, limit=limit)]
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.profiles",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "profiles": items,
            }
        )
        return
    for p in items:
        typer.echo(f"  - {p['id']} ({p['tool']}/{p['mode']}): target={p['target']}")


@history_app.command("regressions")
def history_regressions_cmd(
    ctx: typer.Context,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Filter by benchmark name.")
    ] = None,
    verdict: Annotated[str | None, typer.Option("--verdict", help="Filter by verdict.")] = None,
    since: Annotated[
        str | None, typer.Option("--since", help="ISO-8601 lower bound timestamp.")
    ] = None,
    limit: Annotated[int, typer.Option("--limit", help="Maximum rows.")] = 50,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List persisted regression comparison records."""
    from datetime import datetime

    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    since_dt: datetime | None = None
    if since is not None:
        try:
            since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
        except ValueError as exc:
            typer.echo(f"Invalid --since timestamp '{since}': {exc}", err=True)
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    items = query_regressions(
        storage, benchmark=benchmark, verdict=verdict, since=since_dt, limit=limit
    )
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.regressions",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "regressions": items,
            }
        )
        return
    for r in items:
        typer.echo(
            f"  - {r['comparison_id']} ({r['benchmark']}/{r['metric']}): "
            f"verdict={r['verdict']} base={r['baseline_id']} cand={r['candidate_id']}"
        )


@history_app.command("events")
def history_events_cmd(
    ctx: typer.Context,
    event_type: Annotated[str | None, typer.Option("--event", help="Filter by event type.")] = None,
    verify: Annotated[
        bool, typer.Option("--verify", help="Verify hash-chain integrity on events.jsonl.")
    ] = False,
    limit: Annotated[int, typer.Option("--limit", help="Maximum events.")] = 200,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List canonical history events or verify the tamper-evident hash chain."""
    from caliper.history import verify_history_chain

    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    cal_dir = state.project_root / cfg.storage.directory
    storage = JsonStorage(cal_dir)

    if verify:
        import json

        history_path = cal_dir / "history" / "events.jsonl"
        cp_path = cal_dir / "history" / "checkpoint.json"
        cp = json.loads(cp_path.read_text(encoding="utf-8")) if cp_path.is_file() else None
        report = verify_history_chain(history_path, checkpoint=cp, project_root=cal_dir)
        if json_out:
            emit_json({"schema": HISTORY_JSON_SCHEMA, "command": "history.events.verify", **report})
        elif report["ok"]:
            typer.echo(
                f"History chain OK (chained={report['chained_count']}, "
                f"legacy={report['legacy_count']}, tip_seq={report['tip_seq']})."
            )
        else:
            for brk in report["breaks"]:
                typer.echo(f"Line {brk['line']} [{brk['kind']}]: {brk['message']}", err=True)
        if not report["ok"]:
            raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE))
        return

    items = query_events(storage, event_type=event_type, limit=limit)
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.events",
                "disclaimer": HISTORICAL_EVIDENCE_LABEL,
                "events": items,
            }
        )
        return
    for ev in items:
        typer.echo(f"  - {ev.get('created_at')} [{ev.get('event')}]")


@history_app.command("seal")
def history_seal_cmd(
    ctx: typer.Context,
    output: Annotated[
        str | None, typer.Option("--output", help="Path for portable checkpoint JSON.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Verify the hash chain and write a portable checkpoint JSON file."""
    from pathlib import Path

    from caliper.history import seal_checkpoint

    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    cal_dir = state.project_root / cfg.storage.directory
    history_path = cal_dir / "history" / "events.jsonl"
    out_path = Path(output) if output is not None else cal_dir / "history" / "checkpoint.json"
    try:
        cp = seal_checkpoint(history_path, out_path)
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)) from exc
    if json_out:
        emit_json(
            {
                "schema": HISTORY_JSON_SCHEMA,
                "command": "history.seal",
                "output": str(out_path),
                "checkpoint": cp,
            }
        )
        return
    typer.echo(f"Sealed checkpoint at {out_path} (seq={cp['seq']}, hash={cp['hash'][:12]}...).")


@history_app.command("env-diff")
def history_env_diff_cmd(
    ctx: typer.Context,
    run_a: Annotated[str, typer.Argument(help="First benchmark run ID.")],
    run_b: Annotated[str, typer.Argument(help="Second benchmark run ID.")],
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show environment differences between two benchmark runs."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    try:
        diff = query_env_diff(storage, run_a, run_b)
    except StorageError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    if json_out:
        emit_json({"schema": HISTORY_JSON_SCHEMA, "command": "history.env-diff", **diff})
        return
    cmp = diff["comparability"]
    typer.echo(f"Environment comparability ({run_a} vs {run_b}): {cmp['status']}")
    for d in cmp.get("hard_differences", []) + cmp.get("soft_differences", []):
        typer.echo(f"  - [{d['kind']}] {d['field']}: {d['left']} -> {d['right']}")


@history_app.command("trends")
def history_trends_cmd(
    ctx: typer.Context,
    benchmark: Annotated[str, typer.Option("--benchmark", help="Benchmark name.")],
    metric: Annotated[str, typer.Option("--metric", help="Metric name.")] = "duration_ms",
    limit: Annotated[int, typer.Option("--limit", help="Maximum points.")] = 50,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show median time series with intervals, sample counts, env changes, and flags."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    trend = query_trends(storage, benchmark, metric, limit=limit)
    if json_out:
        emit_json({"schema": HISTORY_JSON_SCHEMA, "command": "history.trends", **trend})
        return
    typer.echo(f"Trend for {benchmark} ({metric}) — {trend['disclaimer']}")
    if trend["sparkline"]:
        import sys

        spark = str(trend["sparkline"])
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        try:
            spark.encode(encoding)
        except (LookupError, UnicodeEncodeError):
            spark = spark.translate(str.maketrans("▁▂▃▄▅▆▇█", "._-=+*#%"))
        typer.echo(f"Sparkline: {spark}")
    typer.echo("| Run ID | Median | CI | N | Env Changed | Flags |")
    typer.echo("|---|---|---|---|---|---|")
    for pt in trend["points"]:
        ci = f"[{pt['ci_lower']}, {pt['ci_upper']}]" if pt["ci_lower"] is not None else "n/a"
        typer.echo(
            f"| `{pt['run_id']}` | {pt['median']} {pt['unit']} | {ci} | "
            f"{pt['sample_count']} | {pt['env_changed']} | {','.join(pt['flags']) or 'none'} |"
        )


@history_app.command("prune")
def history_prune_cmd(
    ctx: typer.Context,
    category: Annotated[
        list[str] | None,
        typer.Option("--category", help="Categories to prune: raw_data, reports, profiles, cache."),
    ] = None,
    apply: Annotated[
        bool,
        typer.Option("--apply", help="Execute deletions (default is --dry-run)."),
    ] = False,
    interactive: Annotated[
        bool, typer.Option("--interactive", help="Prompt interactively for approval.")
    ] = False,
    approval_token: Annotated[
        str | None, typer.Option("--token", help="Explicit approval scope token.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Prune expired non-authoritative artifacts (dry-run by default)."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    try:
        candidates = plan_prune(storage, cfg.storage.retention, categories=category)
        result = execute_prune(
            storage,
            candidates,
            cfg.safety,
            dry_run=not apply,
            interactive=interactive,
            approval_token=approval_token,
        )
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    except SafetyBlockedError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED)) from exc

    if json_out:
        emit_json({"schema": HISTORY_JSON_SCHEMA, "command": "history.prune", **result})
        return
    mode = "DRY-RUN" if result["dry_run"] else "DELETED"
    typer.echo(f"[{mode}] {result['count']} item(s), {result['total_bytes']} bytes")
    for item in result["items"]:
        typer.echo(f"  - [{item['category']}] {item['path']} ({item['reason']})")


@history_app.command("reindex")
def history_reindex_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Rebuild the optional SQLite index strictly from canonical JSON/JSONL."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    counts = rebuild_index(storage)
    if json_out:
        emit_json({"schema": HISTORY_JSON_SCHEMA, "command": "history.reindex", "counts": counts})
        return
    typer.echo(f"Rebuilt SQLite index: {counts}")
