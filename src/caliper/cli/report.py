"""`caliper report` CLI command (L9)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from caliper.cli.support import (
    REPORT_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
)
from caliper.models import ExitCode
from caliper.reporting import ReportKind, generate_report
from caliper.storage import JsonStorage, StorageError


def report_cmd(
    ctx: typer.Context,
    kind: Annotated[
        ReportKind,
        typer.Option("--kind", help="Report kind: run|comparison|experiment|profile|summary."),
    ] = ReportKind.SUMMARY,
    target_id: Annotated[
        str | None, typer.Option("--id", help="Target run/experiment/profile ID.")
    ] = None,
    baseline_id: Annotated[
        str | None, typer.Option("--baseline", help="Baseline run ID for comparison reports.")
    ] = None,
    latest: Annotated[
        bool, typer.Option("--latest", help="Target the latest record for kind.")
    ] = False,
    fmt: Annotated[
        str | None,
        typer.Option("--format", help="Output format: markdown, json, github-md, or both."),
    ] = None,
    output_dir: Annotated[
        Path | None, typer.Option("--output", help="Override report output directory.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Generate deterministic Markdown and JSON reports with verifiable evidence links."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)

    formats: tuple[str, ...]
    if fmt is None:
        formats = tuple(cfg.reporting.formats)
    elif fmt == "both":
        formats = ("markdown", "json")
    elif fmt in ("markdown", "json", "github-md"):
        formats = (fmt,)
    else:
        typer.echo(
            f"Invalid format '{fmt}'. Expected markdown, json, github-md, or both.", err=True
        )
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    out_dir = (
        output_dir.resolve()
        if output_dir
        else (state.project_root / cfg.reporting.output_directory)
    )
    resolved_id = None if latest else target_id

    try:
        res = generate_report(
            storage,
            state.project_root,
            kind,
            target_id=resolved_id,
            baseline_id=baseline_id,
            formats=formats,
            output_dir=out_dir,
        )
    except StorageError as exc:
        if json_out:
            emit_json({"schema": REPORT_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)) from exc

    if json_out:
        emit_json({"schema": REPORT_JSON_SCHEMA, "command": "report", **res})
        return
    typer.echo(f"Generated {kind.value} report {res['report']['report_id']}:")
    for fmt_name, rel_path in res["files"].items():
        typer.echo(f"  - {fmt_name}: {rel_path}")
    typer.echo(f"  - index: {res['index_path']}")
