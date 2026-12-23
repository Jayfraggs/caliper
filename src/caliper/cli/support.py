"""Shared CLI context, JSON output, and config/project loading helpers (L9)."""

from __future__ import annotations

import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated, Any

import typer

if TYPE_CHECKING:
    from caliper.config import CaliperConfig

_ = Annotated

CLI_JSON_SCHEMA = "caliper.cli/1"
INSPECT_JSON_SCHEMA = "caliper.inspect/1"
BENCHMARK_JSON_SCHEMA = "caliper.benchmark/1"
REGRESSION_JSON_SCHEMA = "caliper.regression/1"
OPTIMISE_JSON_SCHEMA = "caliper.optimise/1"
HISTORY_JSON_SCHEMA = "caliper.history/1"
REPORT_JSON_SCHEMA = "caliper.report/1"


@dataclass
class CliContext:
    project_root: Path
    verbose: int
    quiet: bool


def emit_json(payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False)
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        text.encode(encoding)
    except (LookupError, UnicodeEncodeError):
        text = json.dumps(payload, indent=2, ensure_ascii=True)
    typer.echo(text)


def configure_logging(verbose: int, quiet: bool) -> None:
    if quiet:
        level = logging.ERROR
    elif verbose >= 2:
        level = logging.DEBUG
    elif verbose == 1:
        level = logging.INFO
    else:
        level = logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s")


def get_ctx(ctx: typer.Context) -> CliContext:
    if isinstance(ctx.obj, CliContext):
        return ctx.obj
    return CliContext(project_root=Path(".").resolve(), verbose=0, quiet=False)


def load_project_config_or_exit(project_root: Path, *, json_out: bool = False) -> CaliperConfig:
    from caliper.config import CaliperConfig, ConfigError, load_config
    from caliper.models import ExitCode

    cfg_path = project_root / ".caliper" / "config.yaml"
    if not cfg_path.is_file():
        return CaliperConfig()
    try:
        return load_config(cfg_path)
    except ConfigError as exc:
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc


def resolve_project_id(project_root: Path, cfg: CaliperConfig) -> str:
    from caliper.detection import derive_project_id

    proj_path = project_root / cfg.storage.directory / "project.json"
    if proj_path.is_file():
        try:
            data = json.loads(proj_path.read_text(encoding="utf-8"))
            if isinstance(data.get("project_id"), str):
                return str(data["project_id"])
        except (OSError, json.JSONDecodeError):
            pass
    name = project_root.name if cfg.project.name == "auto" else cfg.project.name
    return derive_project_id(name)
