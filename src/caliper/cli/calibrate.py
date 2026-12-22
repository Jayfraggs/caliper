"""CLI commands for `caliper calibrate` and `caliper budget suggest` (T1)."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Annotated

import typer

from caliper.cli.support import CLI_JSON_SCHEMA, emit_json, get_ctx
from caliper.environment import capture_environment
from caliper.models import ExitCode
from caliper.regression.calibration import (
    CalibrationRecord,
    format_calibration_summary,
    machine_noise_label,
    run_machine_reference_workload,
    suggest_budget_yaml,
    summarize_aa_pairs,
)
from caliper.storage import JsonStorage

budget_app = typer.Typer(
    name="budget",
    help="Suggest performance budgets from calibration noise profiles.",
    no_args_is_help=True,
)


def _calibrations_dir(project_root: Path) -> Path:
    return project_root / ".caliper" / "calibrations"


def calibrate_cmd(
    ctx: typer.Context,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Benchmark name to calibrate.")
    ] = None,
    machine: Annotated[
        bool, typer.Option("--machine", help="Run the built-in machine noise reference workload.")
    ] = False,
    pairs: Annotated[
        int, typer.Option("--pairs", min=3, help="Number of A/A run pairs (minimum 3).")
    ] = 5,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show cost estimate without running.")
    ] = False,
    yes: Annotated[
        bool, typer.Option("--yes", help="Confirm execution without interactive prompt.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Measure empirical A/A noise floor and minimum detectable effect (MDE)."""
    state = get_ctx(ctx)
    if not machine and not benchmark:
        typer.echo("Specify either --machine or --benchmark NAME.", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    total_runs = pairs * 2
    target_name = "machine-reference" if machine else str(benchmark)

    if dry_run:
        payload = {
            "schema": CLI_JSON_SCHEMA,
            "command": "calibrate",
            "ok": True,
            "dry_run": True,
            "target": target_name,
            "pairs": pairs,
            "total_runs": total_runs,
        }
        if json_out:
            emit_json(payload)
        else:
            typer.echo(
                f"[dry-run] Would run {total_runs} runs ({pairs} A/A pairs) for {target_name}."
            )
        return

    if not yes:
        typer.echo(
            f"Calibration will execute {total_runs} runs ({pairs} A/A pairs) for {target_name}. "
            "Pass --yes to confirm non-interactive execution.",
            err=True,
        )
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED))

    env = capture_environment()
    storage = JsonStorage(state.project_root / ".caliper")

    if machine:
        aa_pairs = [
            (
                run_machine_reference_workload(samples=20, inner_iters=40_000),
                run_machine_reference_workload(samples=20, inner_iters=40_000),
            )
            for _ in range(pairs)
        ]
        summary = summarize_aa_pairs("duration_ms", aa_pairs)
        label = machine_noise_label(summary.aa_abs_diff_p95_pct)
        record = CalibrationRecord(
            kind="machine",
            benchmark_name="machine-reference",
            environment_id=(
                f"{env.os_name}-{env.architecture}-py{env.python_version}-{env.cpu_count}cpu"
            ),
            pairs=pairs,
            machine_label=label,
            metrics={"duration_ms": summary},
            notes=[
                f"Machine noise label '{label}' based on p95 |A/A diff|="
                f"{summary.aa_abs_diff_p95_pct:g}% (cutoffs: <=3% quiet, <=8% moderate, >8% noisy)."
            ],
        )
    else:
        typer.echo(
            "Benchmark A/A runner requires an existing saved definition; use --machine "
            "to profile host noise directly.",
            err=True,
        )
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    cal_dir = _calibrations_dir(state.project_root)
    cal_dir.mkdir(parents=True, exist_ok=True)
    storage.write_json_atomic(cal_dir / f"{record.id}.json", format_calibration_summary(record))

    if json_out:
        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "calibrate",
                "ok": True,
                "calibration": format_calibration_summary(record),
            }
        )
        return

    typer.echo(
        f"Calibration {record.id} ({record.benchmark_name}, {pairs} pairs, "
        f"label={record.machine_label})"
    )
    for m in record.metrics.values():
        typer.echo(
            f"  {m.metric}: CV={m.cv_median:.2%}, A/A med={m.aa_abs_diff_median_pct:g}%, "
            f"p95={m.aa_abs_diff_p95_pct:g}%, MDE={m.mde_pct}% (power={m.power:.0%})"
        )


@budget_app.command("suggest")
def budget_suggest_cmd(
    ctx: typer.Context,
    benchmark: Annotated[
        str, typer.Option("--benchmark", help="Benchmark name to suggest budgets for.")
    ],
    write: Annotated[
        bool, typer.Option("--write", help="Write `.caliper/budgets.yaml` if it does not exist.")
    ] = False,
) -> None:
    """Print suggested starting-point budget YAML from the latest calibration record."""
    state = get_ctx(ctx)
    cal_dir = _calibrations_dir(state.project_root)
    records: list[CalibrationRecord] = []
    if cal_dir.is_dir():
        for path in sorted(cal_dir.glob("cal-*.json")):
            rec = CalibrationRecord.model_validate_json(path.read_text(encoding="utf-8"))
            if rec.benchmark_name == benchmark:
                records.append(rec)

    if not records:
        typer.echo(
            f"No calibration record found for {benchmark!r}. Run `caliper calibrate` first.",
            err=True,
        )
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    latest = records[-1]
    if not latest.metrics:
        typer.echo(f"Calibration {latest.id} contains no metric summaries.", err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))

    metric_summaries = list(latest.metrics.values())
    blocks = [
        suggest_budget_yaml(
            benchmark,
            metric_summaries[0],
            calibration_id=latest.id,
            environment_id=latest.environment_id,
        )
    ]
    for extra in metric_summaries[1:]:
        import math

        warn = max(1, math.ceil(extra.aa_abs_diff_p95_pct))
        blocks.append(
            f"  - benchmark: {benchmark}\n"
            f"    metric: {extra.metric}\n"
            f"    warning_pct: {warn}\n"
            f"    failure_pct: {warn * 2}\n"
        )
    suggested = "".join(blocks)

    if not write:
        typer.echo(suggested, nl=False)
        return

    budget_path = state.project_root / ".caliper" / "budgets.yaml"
    if budget_path.exists():
        existing = budget_path.read_text(encoding="utf-8")
        diff = "".join(
            difflib.unified_diff(
                existing.splitlines(keepends=True),
                suggested.splitlines(keepends=True),
                fromfile=str(budget_path),
                tofile="suggested-budgets.yaml",
            )
        )
        typer.echo(
            f"Refusing to overwrite existing {budget_path}; review diff below:\n{diff}",
            err=True,
        )
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    budget_path.parent.mkdir(parents=True, exist_ok=True)
    budget_path.write_text(suggested, encoding="utf-8")
    typer.echo(f"Wrote suggested budget to {budget_path}")
