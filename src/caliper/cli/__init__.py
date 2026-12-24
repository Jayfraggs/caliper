"""Caliper CLI package (L9)."""

from __future__ import annotations

import importlib
import shutil
from pathlib import Path
from typing import Annotated, Any

import typer
import typer.core
import typer.main

from caliper import __version__
from caliper.cli.support import (
    CLI_JSON_SCHEMA,
    INSPECT_JSON_SCHEMA,
    CliContext,
    configure_logging,
    emit_json,
    get_ctx,
)

# name -> (module_path, attr_name, is_typer_app, short_help)
_LAZY_COMMANDS: dict[str, tuple[str, str, bool, str]] = {
    "baseline": (
        "caliper.cli.baseline",
        "baseline_app",
        True,
        "Create, list, and inspect immutable baselines.",
    ),
    "benchmark": (
        "caliper.cli.benchmark",
        "benchmark_app",
        True,
        "Define, run, list, compare, and validate benchmarks.",
    ),
    "budget": (
        "caliper.cli.calibrate",
        "budget_app",
        True,
        "Suggest performance budgets from calibration noise profiles.",
    ),
    "calibrate": (
        "caliper.cli.calibrate",
        "calibrate_cmd",
        False,
        "Measure empirical A/A noise floor and minimum detectable effect.",
    ),
    "compare": (
        "caliper.cli.regression",
        "compare_cmd",
        False,
        "Compare a candidate benchmark run against a baseline.",
    ),
    "explain": (
        "caliper.cli.explain_status",
        "explain_cmd",
        False,
        "Deterministically explain a verdict, run, or exit code.",
    ),
    "history": (
        "caliper.cli.history",
        "history_app",
        True,
        "Query performance history, trends, integrity, and SQLite index.",
    ),
    "mcp": (
        "caliper.cli.mcp",
        "mcp_app",
        True,
        "Run the optional stdio Model Context Protocol server.",
    ),
    "optimise": (
        "caliper.cli.optimise",
        "optimise_app",
        True,
        "Guided optimisation experiment lifecycle.",
    ),
    "profile": (
        "caliper.cli.profile",
        "profile_cmd",
        False,
        "Profile CPU, memory, or allocations with raw output preserved.",
    ),
    "regression": (
        "caliper.cli.regression",
        "regression_cmd",
        False,
        "Evaluate stored runs against current baselines.",
    ),
    "report": (
        "caliper.cli.report",
        "report_cmd",
        False,
        "Generate deterministic Markdown and JSON reports.",
    ),
    "review": (
        "caliper.cli.review",
        "review_cmd",
        False,
        "Review a Git diff against stored Caliper evidence.",
    ),
    "skill": (
        "caliper.cli.skill",
        "skill_app",
        True,
        "Install, inspect, and uninstall the bundled Agent Skill.",
    ),
    "status": (
        "caliper.cli.explain_status",
        "status_cmd",
        False,
        "Show a fast, read-only project health summary.",
    ),
}


class _LazyCaliperGroup(typer.core.TyperGroup):
    """Typer group that imports heavy subcommand modules only on invocation."""

    def __init__(self, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)  # type: ignore[arg-type]
        self._lazy_cache: dict[str, Any] = {}
        self._rendering_help = False

    def list_commands(self, ctx: Any) -> list[str]:
        return sorted(set(super().list_commands(ctx)) | set(_LAZY_COMMANDS))

    def format_help(self, ctx: Any, formatter: Any) -> None:
        self._rendering_help = True
        try:
            super().format_help(ctx, formatter)
        finally:
            self._rendering_help = False

    def get_command(self, ctx: Any, cmd_name: str) -> Any:
        cmd = super().get_command(ctx, cmd_name)
        if cmd is not None:
            return cmd
        if cmd_name in self._lazy_cache:
            return self._lazy_cache[cmd_name]
        spec = _LAZY_COMMANDS.get(cmd_name)
        if spec is None:
            return None
        if self._rendering_help:
            return typer.core.TyperCommand(name=cmd_name, help=spec[3], short_help=spec[3])
        mod_path, attr_name, is_sub_app, _ = spec
        mod = importlib.import_module(mod_path)
        target = getattr(mod, attr_name)
        if is_sub_app:
            wrapper = typer.Typer(add_completion=False)
            wrapper.add_typer(target, name=cmd_name)
            grp: Any = typer.main.get_command(wrapper)
            built: Any = grp.commands[cmd_name]
        else:
            wrapper = typer.Typer(add_completion=False)
            wrapper.command(cmd_name)(target)
            built = typer.main.get_command(wrapper)
        built.name = cmd_name
        self._lazy_cache[cmd_name] = built
        return built


app = typer.Typer(
    name="caliper",
    cls=_LazyCaliperGroup,
    help="Caliper local-first performance engineering toolkit.",
    no_args_is_help=True,
    add_completion=False,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"caliper {__version__}")
        raise typer.Exit(code=0)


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
        typer.Option("--project", "--root", help="Project root directory."),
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
    configure_logging(verbose, quiet)
    ctx.obj = CliContext(project_root=project.resolve(), verbose=verbose, quiet=quiet)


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
    from caliper.config import CaliperConfig, render_config_yaml
    from caliper.detection import derive_project_id
    from caliper.environment import build_minimal_project_record, capture_environment
    from caliper.models import ExitCode
    from caliper.storage import JsonStorage
    from caliper.utils import utc_now, utc_now_iso

    state = get_ctx(ctx)
    caliper_dir = state.project_root / ".caliper"
    cfg_path = caliper_dir / "config.yaml"
    proj_path = caliper_dir / "project.json"

    if cfg_path.exists() and not force:
        msg = f"Configuration already exists at {cfg_path}. Use --force to back up and overwrite."
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "command": "init", "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    env = capture_environment()
    cfg = CaliperConfig()
    project_id = derive_project_id(state.project_root.name)
    project_rec = build_minimal_project_record(
        project_id, state.project_root, cfg.project.name, env, created_at_iso=utc_now_iso()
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
            emit_json(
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
    backup_path: Path | None = None
    try:
        storage.ensure_layout()
        if cfg_path.exists() and force:
            backup_dir = caliper_dir / "backups"
            backup_dir.mkdir(parents=True, exist_ok=True)
            stamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
            backup_path = backup_dir / f"{stamp}-config.yaml"
            shutil.copy2(cfg_path, backup_path)

        cfg_path.write_text(render_config_yaml(cfg), encoding="utf-8", newline="\n")
        storage.write_json_atomic(proj_path, project_rec)
    except OSError as exc:
        msg = f"Failed to initialize Caliper in {caliper_dir}: {exc}"
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "command": "init", "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=1) from exc

    if json_out:
        emit_json(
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


@app.command("migrate")
def migrate_cmd(
    ctx: typer.Context,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Preview migration steps without modifying config.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Explicitly migrate `.caliper/config.yaml` to the current schema version with a backup."""
    from caliper.config import (
        CURRENT_CONFIG_VERSION,
        DEFAULT_MIGRATIONS,
        ConfigMigrationError,
    )
    from caliper.models import ExitCode

    state = get_ctx(ctx)
    caliper_dir = state.project_root / ".caliper"
    cfg_path = caliper_dir / "config.yaml"
    backup_dir = caliper_dir / "backups"

    if not cfg_path.is_file():
        msg = f"Configuration file not found: {cfg_path}"
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "command": "migrate", "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    try:
        migrated, applied, backup_path = DEFAULT_MIGRATIONS.migrate_file(
            cfg_path,
            backup_dir,
            CURRENT_CONFIG_VERSION,
            dry_run=dry_run,
        )
    except (ConfigMigrationError, OSError, UnicodeDecodeError) as exc:
        msg = f"Migration failed: {exc}"
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "command": "migrate", "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    if json_out:
        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "migrate",
                "ok": True,
                "dry_run": dry_run,
                "target_version": str(migrated.get("schema_version", CURRENT_CONFIG_VERSION)),
                "applied": applied,
                "backup": str(backup_path) if backup_path else None,
            }
        )
    elif not applied:
        typer.echo(f"Config is already at schema_version {CURRENT_CONFIG_VERSION}.")
    elif dry_run:
        typer.echo(f"[dry-run] Would apply migrations: {', '.join(applied)}")
    else:
        typer.echo(
            f"Migrated {cfg_path} ({', '.join(applied)}) -> {CURRENT_CONFIG_VERSION} "
            f"(backup: {backup_path})"
        )


@app.command("validate")
def validate_cmd(
    ctx: typer.Context,
    checkpoint: Annotated[
        Path | None,
        typer.Option("--checkpoint", help="Optional portable checkpoint JSON to verify against."),
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Validate `.caliper/config.yaml` and all stored JSON/JSONL records."""
    import json

    from caliper.benchmarking import BenchmarkStore
    from caliper.config import ConfigError, load_config
    from caliper.experiments import ExperimentStore
    from caliper.history import check_index_drift, verify_history_chain
    from caliper.models import ExitCode
    from caliper.storage import JsonStorage, StorageError

    state = get_ctx(ctx)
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
    bench_store = BenchmarkStore(storage)
    data_errors.extend(bench_store.validate_runs_and_baselines())
    data_errors.extend(check_index_drift(storage))

    # Validate experiment references
    exp_store = ExperimentStore(storage)
    for exp in exp_store.list_all():
        for run_ref in (exp.baseline_benchmark_id, exp.candidate_benchmark_id):
            if run_ref and not bench_store.summary_path(run_ref).is_file():
                data_errors.append(f"Experiment {exp.id}: missing referenced run {run_ref}.")
        if exp.baseline_id:
            bpath = bench_store.baseline_dir(exp.benchmark_name) / f"{exp.baseline_id}.json"
            if not bpath.is_file():
                data_errors.append(
                    f"Experiment {exp.id}: missing referenced baseline {exp.baseline_id}."
                )

    # Validate report index and evidence links
    rep_index = caliper_dir / "reports" / "index.json"
    if rep_index.is_file():
        try:
            idx_data = storage.read_json(rep_index)
            for entry in idx_data.get("reports", []):
                for rel in entry.get("files", {}).values():
                    if not (caliper_dir / rel).is_file():
                        data_errors.append(f"Report index missing artifact file: {rel}")
                for link in entry.get("evidence_links", []):
                    if not (caliper_dir / link).exists():
                        data_errors.append(f"Report {entry.get('report_id')}: broken link {link}")
        except StorageError as exc:
            data_errors.append(str(exc))

    # Validate persisted regression comparison records
    reg_dir = caliper_dir / "regressions"
    if reg_dir.is_dir():
        from pydantic import ValidationError

        from caliper.regression import RegressionResult

        for reg_path in sorted(reg_dir.glob("cmp-*.json")):
            try:
                rec = RegressionResult.model_validate(storage.read_json(reg_path))
            except (StorageError, ValidationError) as exc:
                data_errors.append(f"Invalid regression record {reg_path.name}: {exc}")
                continue
            for run_ref in (rec.baseline_id, rec.candidate_id):
                if not bench_store.summary_path(run_ref).is_file():
                    data_errors.append(
                        f"Regression {rec.comparison_id}: missing referenced run {run_ref}."
                    )

    # Check orphaned raw benchmark directories (no matching summary)
    raw_root = caliper_dir / "benchmarks" / "raw"
    if raw_root.is_dir():
        for raw_dir in sorted(raw_root.iterdir()):
            if raw_dir.is_dir() and not bench_store.summary_path(raw_dir.name).is_file():
                data_errors.append(f"Orphaned raw benchmark directory: {raw_dir.name}")

    # Verify history hash chain (and external checkpoint if provided)
    history_path = caliper_dir / "history" / "events.jsonl"
    cp_data: dict[str, object] | None = None
    if checkpoint is not None:
        try:
            cp_data = json.loads(checkpoint.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            data_errors.append(f"Invalid checkpoint file {checkpoint}: {exc}")
    elif (caliper_dir / "history" / "checkpoint.json").is_file():
        try:
            cp_data = json.loads(
                (caliper_dir / "history" / "checkpoint.json").read_text(encoding="utf-8")
            )
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            data_errors.append(f"Invalid history checkpoint.json: {exc}")

    if history_path.is_file() or cp_data is not None:
        chain_res = verify_history_chain(history_path, checkpoint=cp_data, project_root=caliper_dir)
        for brk in chain_res["breaks"]:
            data_errors.append(f"History chain break (line {brk['line']}): {brk['message']}")

    ok = not config_errors and not data_errors
    if json_out:
        emit_json(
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
    from caliper.environment import run_doctor
    from caliper.models import ExitCode

    state = get_ctx(ctx)
    report = run_doctor(state.project_root)

    if json_out:
        from caliper.config import CURRENT_CONFIG_VERSION

        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "doctor",
                "toolkit_version": __version__,
                "config_schema": CURRENT_CONFIG_VERSION,
                "record_schemas": {
                    "project": "1.0",
                    "benchmark": "1.0",
                    "baseline": "1.0",
                    "profile": "1.0",
                    "regression": "1.0",
                    "experiment": "1.0",
                    "report": "1.0",
                    "history_event": "1.0",
                },
                **report.to_dict(),
            }
        )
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
    deep: Annotated[bool, typer.Option("--deep", help="Scan source imports statically.")] = False,
    save: Annotated[bool, typer.Option("--save", help="Persist `.caliper/project.json`.")] = False,
    project: Annotated[
        Path | None, typer.Option("--project", "--root", help="Project root.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Inspect a project read-only without executing any project code."""
    from caliper.detection import inspect_project, save_project_inspection

    state = get_ctx(ctx)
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
        emit_json(payload)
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
    from caliper.integrations import CapabilityRegistry, register_detection_capabilities

    state = get_ctx(ctx)
    reg = register_detection_capabilities(CapabilityRegistry())
    caps = reg.check_all()

    if json_out:
        emit_json(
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
