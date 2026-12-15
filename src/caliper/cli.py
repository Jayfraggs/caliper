"""Caliper CLI (L7)."""

from __future__ import annotations

import json
import logging
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

import typer

from caliper import __version__
from caliper.benchmarking import BenchmarkStore
from caliper.config import CaliperConfig, ConfigError, load_config, render_config_yaml
from caliper.detection import derive_project_id, inspect_project, save_project_inspection
from caliper.environment import build_minimal_project_record, capture_environment, run_doctor
from caliper.integrations import CapabilityRegistry, register_detection_capabilities
from caliper.models import ExitCode
from caliper.storage import JsonStorage
from caliper.utils import utc_now, utc_now_iso

CLI_JSON_SCHEMA = "caliper.cli/1"
INSPECT_JSON_SCHEMA = "caliper.inspect/1"

app = typer.Typer(
    name="caliper",
    help="Caliper local-first performance engineering toolkit.",
    no_args_is_help=True,
    add_completion=False,
)


@dataclass
class CliContext:
    project_root: Path
    verbose: int
    quiet: bool


def _emit_json(payload: dict[str, Any]) -> None:
    typer.echo(json.dumps(payload, indent=2, ensure_ascii=False))


def _configure_logging(verbose: int, quiet: bool) -> None:
    if quiet:
        level = logging.ERROR
    elif verbose >= 2:
        level = logging.DEBUG
    elif verbose == 1:
        level = logging.INFO
    else:
        level = logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"caliper {__version__}")
        raise typer.Exit(code=int(ExitCode.SUCCESS))


@app.callback()
def main(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option(
            "--version",
            help="Show Caliper version and exit.",
            callback=_version_callback,
            is_eager=True,
        ),
    ] = False,
    project: Annotated[
        Path,
        typer.Option(
            "--project",
            "--root",
            help="Project root directory.",
        ),
    ] = Path("."),
    verbose: Annotated[
        int,
        typer.Option("-v", "--verbose", count=True, help="Increase verbosity."),
    ] = 0,
    quiet: Annotated[
        bool,
        typer.Option("-q", "--quiet", help="Suppress non-error output."),
    ] = False,
) -> None:
    """Caliper performance engineering CLI."""
    _ = version
    _configure_logging(verbose, quiet)
    ctx.obj = CliContext(
        project_root=project.resolve(),
        verbose=verbose,
        quiet=quiet,
    )


def _get_ctx(ctx: typer.Context) -> CliContext:
    if isinstance(ctx.obj, CliContext):
        return ctx.obj
    return CliContext(project_root=Path(".").resolve(), verbose=0, quiet=False)


@app.command("init")
def init_cmd(
    ctx: typer.Context,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Preview changes without writing files.")
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Back up and overwrite existing config.yaml.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Initialize `.caliper/` in the project root."""
    state = _get_ctx(ctx)
    caliper_dir = state.project_root / ".caliper"
    cfg_path = caliper_dir / "config.yaml"
    proj_path = caliper_dir / "project.json"

    if cfg_path.exists() and not force:
        msg = f"Configuration already exists at {cfg_path}. Use --force to back up and overwrite."
        if json_out:
            _emit_json({"schema": CLI_JSON_SCHEMA, "command": "init", "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    env = capture_environment()
    cfg = CaliperConfig()
    project_id = derive_project_id(state.project_root.name)
    project_rec = build_minimal_project_record(
        project_id,
        state.project_root,
        cfg.project.name,
        env,
        created_at_iso=utc_now_iso(),
    )

    if dry_run:
        actions = [
            f"create directory tree under {caliper_dir}",
            f"write {cfg_path}",
            f"write {proj_path}",
            f"write {caliper_dir / '.gitignore'}",
        ]
        if cfg_path.exists() and force:
            actions.insert(0, f"backup {cfg_path} to {caliper_dir / 'backups'}")
        if json_out:
            _emit_json(
                {
                    "schema": CLI_JSON_SCHEMA,
                    "command": "init",
                    "ok": True,
                    "dry_run": True,
                    "actions": actions,
                }
            )
        elif not state.quiet:
            for act in actions:
                typer.echo(f"[dry-run] {act}")
        return

    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()

    backup_path: Path | None = None
    if cfg_path.exists() and force:
        backup_dir = caliper_dir / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
        backup_path = backup_dir / f"{stamp}-config.yaml"
        shutil.copy2(cfg_path, backup_path)

    cfg_path.write_text(render_config_yaml(cfg), encoding="utf-8", newline="\n")
    storage.write_json_atomic(proj_path, project_rec)

    if json_out:
        _emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "init",
                "ok": True,
                "dry_run": False,
                "caliper_dir": str(caliper_dir),
                "project_id": project_id,
                "backup": str(backup_path) if backup_path else None,
            }
        )
    elif not state.quiet:
        typer.echo(f"Initialized Caliper in {caliper_dir} (project_id={project_id})")


@app.command("validate")
def validate_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Validate `.caliper/config.yaml` and all stored JSON/JSONL records."""
    state = _get_ctx(ctx)
    caliper_dir = state.project_root / ".caliper"
    cfg_path = caliper_dir / "config.yaml"

    config_errors: list[str] = []
    data_errors: list[str] = []

    try:
        load_config(cfg_path)
    except ConfigError as exc:
        config_errors.append(str(exc))

    storage = JsonStorage(caliper_dir)
    data_errors.extend(storage.validate_store())
    data_errors.extend(BenchmarkStore(storage).validate_runs_and_baselines())

    ok = not config_errors and not data_errors
    if json_out:
        _emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "validate",
                "ok": ok,
                "config_errors": config_errors,
                "data_errors": data_errors,
            }
        )
    elif ok:
        if not state.quiet:
            typer.echo("Validation passed: configuration and stored data are valid.")
    else:
        for err in config_errors + data_errors:
            typer.echo(err, err=True)

    if config_errors:
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
    if data_errors:
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE))


@app.command("doctor")
def doctor_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Check environment, dependencies, storage locks, and tool capabilities."""
    state = _get_ctx(ctx)
    report = run_doctor(state.project_root)

    if json_out:
        _emit_json({"schema": CLI_JSON_SCHEMA, "command": "doctor", **report.to_dict()})
    elif not state.quiet:
        typer.echo(
            f"Caliper doctor: OS={report.environment.os_name} "
            f"Python={report.environment.python_version}"
        )
        for chk in report.checks:
            tag = "PASS" if chk.ok else "FAIL"
            typer.echo(f"  {tag}  {chk.name}: {chk.detail}")
        if report.capabilities:
            typer.echo("Capabilities:")
            for cap in report.capabilities:
                typer.echo(f"  - {cap.name}: {cap.status.value} ({cap.reason})")

    if not report.ok:
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))


@app.command("inspect")
def inspect_cmd(
    ctx: typer.Context,
    deep: Annotated[
        bool, typer.Option("--deep", help="Scan source imports statically to upgrade findings.")
    ] = False,
    save: Annotated[bool, typer.Option("--save", help="Persist `.caliper/project.json`.")] = False,
    project: Annotated[
        Path | None, typer.Option("--project", "--root", help="Project root to inspect.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Inspect a project read-only without executing any project code."""
    state = _get_ctx(ctx)
    target = project.resolve() if project is not None else state.project_root
    report = inspect_project(target, deep=deep)
    saved_path: Path | None = None
    if save:
        saved_path = save_project_inspection(target, report)

    if json_out:
        payload = report.model_dump(mode="json")
        payload["schema"] = INSPECT_JSON_SCHEMA
        if saved_path is not None:
            payload["saved_to"] = str(saved_path)
        _emit_json(payload)
        return

    if state.quiet:
        return

    typer.echo(f"Project: {report.project_name} ({report.project_id}) [{report.detection_mode}]")
    if report.truncated:
        typer.echo(f"Truncated: {', '.join(report.truncation_reasons)}")
    for r in report.roots:
        ecos = ", ".join(r.ecosystems) if r.ecosystems else "none (generic)"
        typer.echo(f"\nRoot: {r.root} | ecosystems: {ecos}")
        if r.note:
            typer.echo(f"  Note: {r.note}")
        for f in r.findings:
            ver = f" {f.version}" if f.version else ""
            ev = ", ".join(f"{e.path}:{e.ref}" for e in f.evidence[:2])
            typer.echo(
                f"  - [{f.confidence.value}] {f.category.value}: {f.name}{ver} "
                f"({f.declared_vs_observed.value}) [{ev}]"
            )
        for c in r.conflicts:
            typer.echo(f"  ! Conflict ({c.category}): {c.message}")
        for m in r.missing_tools:
            typer.echo(f"  ? Missing: {m}")
        for s in r.suggestions:
            typer.echo(f"  * Suggestion: {s.title} — {s.reason}")
    if saved_path is not None:
        typer.echo(f"\nSaved project metadata to {saved_path}")


@app.command("integrations")
def integrations_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List registered profiler and benchmark integrations and their capability status."""
    state = _get_ctx(ctx)
    reg = register_detection_capabilities(CapabilityRegistry())
    caps = reg.check_all()

    if json_out:
        _emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "integrations",
                "ok": True,
                "integrations": [c.model_dump(mode="json") for c in caps],
            }
        )
        return

    if state.quiet:
        return

    typer.echo("Registered integrations:")
    for c in caps:
        typer.echo(f"  - {c.name} [{c.category}]: {c.status.value} ({c.reason})")
