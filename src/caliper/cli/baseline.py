"""`caliper baseline` CLI sub-app (L9)."""

from __future__ import annotations

from typing import Annotated

import typer

from caliper.benchmarking import BaselineError, BaselineExistsError, BenchmarkStore
from caliper.cli.support import (
    BENCHMARK_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
)
from caliper.models import ExitCode
from caliper.storage import JsonStorage, StorageError

baseline_app = typer.Typer(
    name="baseline",
    help="Create, list, and inspect immutable benchmark baselines.",
    no_args_is_help=True,
)


@baseline_app.command("create")
def baseline_create_cmd(
    ctx: typer.Context,
    run_id: Annotated[str, typer.Argument(help="Completed benchmark run ID.")],
    label: Annotated[
        str | None,
        typer.Option("--label", help="Optional label (e.g. main, release)."),
    ] = None,
    replace: Annotated[
        bool, typer.Option("--replace", help="Supersede existing baseline for this benchmark.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Create an immutable baseline from a completed benchmark run."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    try:
        run = store.get_run(run_id)
        base = store.save_baseline(run, replace=replace, label=label)
    except BaselineExistsError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    except (BaselineError, StorageError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE)) from exc

    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "baseline.create",
                "baseline": base.model_dump(mode="json"),
            }
        )
        return
    lbl = f" label={base.label}" if base.label else ""
    typer.echo(
        f"Created baseline {base.id} for {base.benchmark_name} (run={base.benchmark_id}){lbl}"
    )
    if base.label == "production-reference":
        typer.echo(
            "Caveat: label asserted by the user; Caliper does not verify that the "
            "environment is production-like.",
            err=True,
        )


@baseline_app.command("list")
def baseline_list_cmd(
    ctx: typer.Context,
    name: Annotated[str | None, typer.Option("--name", help="Filter by benchmark name.")] = None,
    label: Annotated[str | None, typer.Option("--label", help="Filter by baseline label.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List immutable baselines."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    storage = JsonStorage(state.project_root / cfg.storage.directory)
    store = BenchmarkStore(storage)
    b_root = storage.root / "baselines"
    names = (
        [name]
        if name
        else ([d.name for d in sorted(b_root.iterdir()) if d.is_dir()] if b_root.is_dir() else [])
    )
    items = []
    for bname in names:
        items.extend(store.list_baselines(bname))
    if label is not None:
        items = [b for b in items if b.label == label]
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "baseline.list",
                "baselines": [b.model_dump(mode="json") for b in items],
            }
        )
        return
    for b in items:
        lbl = f" label={b.label}" if b.label else ""
        sup = f" supersedes={b.supersedes}" if b.supersedes else ""
        typer.echo(f"{b.id}  {b.benchmark_name}  run={b.benchmark_id}{lbl}{sup}")


@baseline_app.command("show")
def baseline_show_cmd(
    ctx: typer.Context,
    benchmark_name: Annotated[str, typer.Argument(help="Benchmark name.")],
    label: Annotated[str | None, typer.Option("--label", help="Filter by baseline label.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show the current baseline (or latest for --label) for a benchmark."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    if label is not None:
        matches = [b for b in store.list_baselines(benchmark_name) if b.label == label]
        base = matches[-1] if matches else None
    else:
        base = store.get_current_baseline(benchmark_name)
    if base is None:
        typer.echo(f"No baseline found for {benchmark_name!r}.", err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "baseline.show",
                "baseline": base.model_dump(mode="json"),
            }
        )
        return
    lbl = f" label={base.label}" if base.label else ""
    typer.echo(f"Baseline {base.id} ({base.benchmark_name}): run={base.benchmark_id}{lbl}")
