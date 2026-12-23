"""`caliper benchmark` CLI sub-app (L9)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
import yaml
from pydantic import ValidationError

from caliper.benchmarking import (
    AdapterRegistry,
    AdapterUnavailableError,
    BaselineError,
    BenchmarkAdapterName,
    BenchmarkDefinition,
    BenchmarkExecutor,
    BenchmarkStatus,
    BenchmarkStore,
    DefinitionError,
    RunLockHeldError,
    load_definition,
    resolve_sampling_plan,
    status_to_exit_code,
)
from caliper.cli.support import (
    BENCHMARK_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
    resolve_project_id,
)
from caliper.comparison import compare_runs
from caliper.detection import inspect_project
from caliper.models import ExitCode
from caliper.safety import SafetyBlockedError
from caliper.storage import JsonStorage, StorageError

benchmark_app = typer.Typer(
    name="benchmark",
    help="Define, run, list, compare, and validate benchmarks.",
    invoke_without_command=True,
)


def _discover_definitions(
    project_root: Path, caliper_dir_name: str
) -> list[tuple[Path, BenchmarkDefinition]]:
    defs_dir = project_root / caliper_dir_name / "benchmarks" / "definitions"
    if not defs_dir.is_dir():
        return []
    out: list[tuple[Path, BenchmarkDefinition]] = []
    for p in sorted(defs_dir.glob("*.yaml")) + sorted(defs_dir.glob("*.yml")):
        out.append((p, load_definition(p)))
    return out


def _execute_benchmark_run(
    ctx: typer.Context,
    *,
    list_defs: bool,
    name: str | None,
    suite: str | None,
    file: Path | None,
    iterations: int | None,
    warmup: int | None,
    json_out: bool,
    baseline_id: str | None,
    save_baseline: bool,
    report_out: bool,
    dry_run: bool,
    timeout: int | None,
) -> None:
    _ = report_out
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)

    try:
        if file is not None:
            defs = [(file, load_definition(file))]
        else:
            defs = _discover_definitions(state.project_root, cfg.storage.directory)
    except DefinitionError as exc:
        if json_out:
            emit_json({"schema": BENCHMARK_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    if name is not None:
        defs = [(p, d) for p, d in defs if d.name == name]
    if suite is not None:
        defs = [(p, d) for p, d in defs if suite in d.suite]

    if list_defs:
        items = [
            {
                "name": d.name,
                "category": d.category.value,
                "adapter": d.adapter.value,
                "suite": d.suite,
                "path": str(p),
            }
            for p, d in defs
        ]
        if json_out:
            emit_json(
                {"schema": BENCHMARK_JSON_SCHEMA, "command": "benchmark.list", "definitions": items}
            )
        else:
            for item in items:
                typer.echo(f"- {item['name']} [{item['adapter']}] ({item['path']})")
        return

    if not defs:
        msg = "No matching benchmark definitions found."
        if json_out:
            emit_json({"schema": BENCHMARK_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    if dry_run:
        previews = []
        reg = AdapterRegistry()
        for _, d in defs:
            ad = reg.get(d.adapter.value)
            plan = resolve_sampling_plan(
                d,
                cfg,
                cli_warmup=warmup,
                cli_iterations=iterations,
                adapter_honor_mode=ad.sampling_honor_mode,
            )
            inv = ad.build_invocation(
                d,
                plan,
                (state.project_root / d.working_dir).resolve(),
                state.project_root / cfg.storage.directory / "cache" / "dry_run",
            )
            previews.append(
                {
                    "name": d.name,
                    "adapter": d.adapter.value,
                    "argv": list(inv.argv),
                    "cwd": str((state.project_root / d.working_dir).resolve()),
                    "env_keys": sorted(inv.env.keys()),
                    "timeout_seconds": timeout
                    or d.timeout_seconds
                    or cfg.benchmarking.timeout_seconds,
                    "sampling_plan": plan.model_dump(mode="json"),
                }
            )
        if json_out:
            emit_json({"schema": BENCHMARK_JSON_SCHEMA, "dry_run": True, "benchmarks": previews})
        else:
            for pv in previews:
                typer.echo(
                    f"[dry-run] {pv['name']} ({pv['adapter']}): argv={pv['argv']} cwd={pv['cwd']}"
                )
        return

    executor = BenchmarkExecutor(state.project_root, cfg)
    project_id = resolve_project_id(state.project_root, cfg)
    runs_out: list[dict[str, object]] = []
    worst_exit = ExitCode.SUCCESS

    for _, d in defs:
        try:
            run = executor.run_definition(
                d,
                project_id=project_id,
                cli_warmup=warmup,
                cli_iterations=iterations,
                cli_timeout=timeout,
            )
        except RunLockHeldError as exc:
            if json_out:
                emit_json({"schema": BENCHMARK_JSON_SCHEMA, "ok": False, "error": str(exc)})
            else:
                typer.echo(str(exc), err=True)
            raise typer.Exit(code=int(ExitCode.RUN_LOCK_HELD)) from exc
        except AdapterUnavailableError as exc:
            if json_out:
                emit_json({"schema": BENCHMARK_JSON_SCHEMA, "ok": False, "error": str(exc)})
            else:
                typer.echo(str(exc), err=True)
            raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE)) from exc
        except SafetyBlockedError as exc:
            if json_out:
                emit_json({"schema": BENCHMARK_JSON_SCHEMA, "ok": False, "error": str(exc)})
            else:
                typer.echo(str(exc), err=True)
            raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED)) from exc

        code = status_to_exit_code(run.status)
        if code != ExitCode.SUCCESS and worst_exit == ExitCode.SUCCESS:
            worst_exit = code

        saved_base_id: str | None = None
        if save_baseline and run.status == BenchmarkStatus.COMPLETED:
            try:
                base = executor.store.save_baseline(run, replace=True)
                saved_base_id = base.id
            except BaselineError:
                pass

        comp_dict: dict[str, object] | None = None
        if baseline_id and run.status == BenchmarkStatus.COMPLETED:
            try:
                base_run = executor.store.resolve_run_or_baseline(
                    baseline_id, benchmark_name=d.name
                )
                comp_dict = compare_runs(base_run, run).model_dump(mode="json")
            except StorageError:
                comp_dict = {"error": f"Baseline run {baseline_id!r} not found"}

        if not json_out and not state.quiet:
            typer.echo(f"Run {run.id} ({run.definition_name}): status={run.status.value}")
            for m_name, m_sum in run.summaries.items():
                typer.echo(f"  {m_name}: n={m_sum.count} median={m_sum.median} {m_sum.unit}")

        runs_out.append(
            {
                "run": run.model_dump(mode="json"),
                "saved_baseline_id": saved_base_id,
                "informational_comparison": comp_dict,
            }
        )

    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.run",
                "ok": worst_exit == ExitCode.SUCCESS,
                "results": runs_out,
            }
        )

    if worst_exit != ExitCode.SUCCESS:
        raise typer.Exit(code=int(worst_exit))


@benchmark_app.callback(invoke_without_command=True)
def benchmark_main(
    ctx: typer.Context,
    list_defs: Annotated[bool, typer.Option("--list", help="List matching definitions.")] = False,
    name: Annotated[str | None, typer.Option("--name", help="Benchmark name to run.")] = None,
    suite: Annotated[str | None, typer.Option("--suite", help="Suite tag to run.")] = None,
    file: Annotated[Path | None, typer.Option("--file", help="Path to definition YAML.")] = None,
    iterations: Annotated[
        int | None, typer.Option("--iterations", help="Measurement iterations.")
    ] = None,
    warmup: Annotated[int | None, typer.Option("--warmup", help="Warmup iterations.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
    baseline: Annotated[
        str | None, typer.Option("--baseline", help="Run ID for informational comparison.")
    ] = None,
    save_baseline: Annotated[
        bool, typer.Option("--save-baseline", help="Save completed run as baseline.")
    ] = False,
    report: Annotated[bool, typer.Option("--report", help="Include detailed summary.")] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show planned invocation without running.")
    ] = False,
    timeout: Annotated[int | None, typer.Option("--timeout", help="Timeout in seconds.")] = None,
) -> None:
    """Run benchmarks or invoke a benchmark subcommand."""
    if ctx.invoked_subcommand is not None:
        return
    _execute_benchmark_run(
        ctx,
        list_defs=list_defs,
        name=name,
        suite=suite,
        file=file,
        iterations=iterations,
        warmup=warmup,
        json_out=json_out,
        baseline_id=baseline,
        save_baseline=save_baseline,
        report_out=report,
        dry_run=dry_run,
        timeout=timeout,
    )


@benchmark_app.command("run")
def benchmark_run_cmd(
    ctx: typer.Context,
    list_defs: Annotated[bool, typer.Option("--list", help="List matching definitions.")] = False,
    name: Annotated[str | None, typer.Option("--name", help="Benchmark name to run.")] = None,
    suite: Annotated[str | None, typer.Option("--suite", help="Suite tag to run.")] = None,
    file: Annotated[Path | None, typer.Option("--file", help="Path to definition YAML.")] = None,
    iterations: Annotated[
        int | None, typer.Option("--iterations", help="Measurement iterations.")
    ] = None,
    warmup: Annotated[int | None, typer.Option("--warmup", help="Warmup iterations.")] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
    baseline: Annotated[
        str | None, typer.Option("--baseline", help="Run ID for informational comparison.")
    ] = None,
    save_baseline: Annotated[
        bool, typer.Option("--save-baseline", help="Save completed run as baseline.")
    ] = False,
    report: Annotated[bool, typer.Option("--report", help="Include detailed summary.")] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show planned invocation without running.")
    ] = False,
    timeout: Annotated[int | None, typer.Option("--timeout", help="Timeout in seconds.")] = None,
) -> None:
    """Run one or more benchmark definitions."""
    _execute_benchmark_run(
        ctx,
        list_defs=list_defs,
        name=name,
        suite=suite,
        file=file,
        iterations=iterations,
        warmup=warmup,
        json_out=json_out,
        baseline_id=baseline,
        save_baseline=save_baseline,
        report_out=report,
        dry_run=dry_run,
        timeout=timeout,
    )


@benchmark_app.command("new")
def benchmark_new_cmd(
    ctx: typer.Context,
    name: Annotated[str, typer.Option("--name", help="Definition name.")] = "microbenchmark",
    adapter: Annotated[
        BenchmarkAdapterName | None, typer.Option("--adapter", help="Adapter name.")
    ] = None,
    command: Annotated[
        list[str] | None, typer.Option("--command", help="Command argv tokens.")
    ] = None,
    suite: Annotated[list[str] | None, typer.Option("--suite", help="Suite tags.")] = None,
    from_inspect: Annotated[
        bool, typer.Option("--from-inspect", help="Infer adapter from `caliper inspect`.")
    ] = True,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Scaffold a benchmark definition under `.caliper/benchmarks/definitions/`."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    chosen_adapter = adapter or BenchmarkAdapterName.GENERIC
    if adapter is None and from_inspect:
        rep = inspect_project(state.project_root)
        for r in rep.roots:
            for f in r.findings:
                if f.category.value == "benchmark_framework":
                    if f.name == "pytest-benchmark":
                        chosen_adapter = BenchmarkAdapterName.PYTEST_BENCHMARK
                    elif f.name == "pyperf":
                        chosen_adapter = BenchmarkAdapterName.PYPERF
                    elif f.name == "criterion":
                        chosen_adapter = BenchmarkAdapterName.CRITERION
                    elif f.name == "benchmark.js":
                        chosen_adapter = BenchmarkAdapterName.BENCHMARKJS
                    elif f.name == "jmh":
                        chosen_adapter = BenchmarkAdapterName.JMH
                    elif f.name in {"benchmarkdotnet", "BenchmarkDotNet"}:
                        chosen_adapter = BenchmarkAdapterName.BENCHMARK_DOTNET
                    elif f.name in {"go-test-bench", "go test -bench"}:
                        chosen_adapter = BenchmarkAdapterName.GO_TEST_BENCH
                    elif f.name in {"google-benchmark", "benchmark"}:
                        chosen_adapter = BenchmarkAdapterName.GOOGLE_BENCHMARK

    try:
        defn = BenchmarkDefinition(
            name=name,
            adapter=chosen_adapter,
            command=command or ["python3", "-c", "pass"],
            suite=suite or ["core"],
        )
    except ValidationError as exc:
        msg = f"Invalid benchmark definition: {exc}"
        if json_out:
            emit_json(
                {
                    "schema": BENCHMARK_JSON_SCHEMA,
                    "command": "benchmark.new",
                    "ok": False,
                    "error": msg,
                }
            )
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc
    defs_dir = state.project_root / cfg.storage.directory / "benchmarks" / "definitions"
    out_path = defs_dir / f"{name}.yaml"
    try:
        defs_dir.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            yaml.safe_dump(defn.model_dump(mode="json"), sort_keys=False),
            encoding="utf-8",
            newline="\n",
        )
    except OSError as exc:
        msg = f"Cannot write benchmark definition {out_path}: {exc}"
        if json_out:
            emit_json(
                {
                    "schema": BENCHMARK_JSON_SCHEMA,
                    "command": "benchmark.new",
                    "ok": False,
                    "error": msg,
                }
            )
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=1) from exc
    if json_out:
        emit_json(
            {"schema": BENCHMARK_JSON_SCHEMA, "command": "benchmark.new", "path": str(out_path)}
        )
    else:
        typer.echo(f"Created benchmark definition: {out_path} (adapter={chosen_adapter.value})")


@benchmark_app.command("validate")
def benchmark_validate_cmd(
    ctx: typer.Context,
    file: Annotated[
        list[Path] | None,
        typer.Option("--file", help="Path(s) to standalone definition YAML files to validate."),
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Validate benchmark definitions and stored runs."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    config_errors: list[str] = []
    data_errors: list[str] = []
    if file:
        for p in file:
            try:
                load_definition(p)
            except DefinitionError as exc:
                config_errors.append(str(exc))
    else:
        defs_dir = state.project_root / cfg.storage.directory / "benchmarks" / "definitions"
        if defs_dir.is_dir():
            for p in sorted(defs_dir.glob("*.yaml")) + sorted(defs_dir.glob("*.yml")):
                try:
                    load_definition(p)
                except DefinitionError as exc:
                    config_errors.append(str(exc))

    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    data_errors.extend(store.validate_runs_and_baselines())
    errors = config_errors + data_errors
    ok = not errors
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.validate",
                "ok": ok,
                "errors": errors,
            }
        )
    elif ok:
        typer.echo("All benchmark definitions and stored runs are valid.")
    else:
        for e in errors:
            typer.echo(e, err=True)
    if config_errors:
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
    if data_errors:
        raise typer.Exit(code=int(ExitCode.VALIDATION_OR_CORRECTNESS_FAILURE))


@benchmark_app.command("runs")
def benchmark_runs_cmd(
    ctx: typer.Context,
    name: Annotated[str | None, typer.Option("--name", help="Filter by definition name.")] = None,
    status: Annotated[
        BenchmarkStatus | None, typer.Option("--status", help="Filter by status.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List stored benchmark runs."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    runs = store.list_runs(definition_name=name, status=status)
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.runs",
                "runs": [r.model_dump(mode="json") for r in runs],
            }
        )
        return
    for r in runs:
        typer.echo(f"{r.id}  {r.definition_name}  {r.status.value}  {r.started_at.isoformat()}")


@benchmark_app.command("show")
def benchmark_show_cmd(
    ctx: typer.Context,
    run_id: Annotated[str, typer.Argument(help="Benchmark run ID.")],
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show a stored benchmark run summary."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    try:
        run = store.get_run(run_id)
    except StorageError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from exc
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.show",
                "run": run.model_dump(mode="json"),
            }
        )
        return
    typer.echo(f"Run {run.id} ({run.definition_name}): status={run.status.value}")
    for m, s in run.summaries.items():
        typer.echo(f"  {m}: n={s.count} median={s.median} mean={s.mean} {s.unit}")


@benchmark_app.command("compare")
def benchmark_compare_cmd(
    ctx: typer.Context,
    run_a: Annotated[str, typer.Argument(help="Baseline run ID, baseline ID, label, or latest.")],
    run_b: Annotated[str, typer.Argument(help="Candidate run ID, baseline ID, label, or latest.")],
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Informationally compare two stored benchmark runs (no regression verdict)."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    try:
        a = store.resolve_run_or_baseline(run_a)
        b = store.resolve_run_or_baseline(run_b)
    except StorageError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE)) from exc
    comp = compare_runs(a, b)
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.compare",
                "comparison": comp.model_dump(mode="json"),
            }
        )
        return
    typer.echo(
        f"Comparing {a.id} -> {b.id} (definition match: {comp.definition_fingerprint_match})"
    )
    for m in comp.metrics:
        typer.echo(
            f"  {m.metric}: {m.neutral_description} (n={m.baseline_count} vs {m.candidate_count})"
        )


@benchmark_app.command("adapters")
def benchmark_adapters_cmd(
    ctx: typer.Context,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """List benchmark adapters, capability statuses, and sampling support."""
    _ = ctx
    reg = AdapterRegistry()
    caps = reg.capability_summary()
    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.adapters",
                "adapters": [c.model_dump(mode="json") for c in caps],
            }
        )
        return
    for c in caps:
        verified = c.detail.get("real_tool_verified", False)
        tag = "Verified" if verified else "real tool NOT RUN"
        typer.echo(f"- {c.name}: {c.status.value} ({tag}) — {c.reason}")


@benchmark_app.command("ab")
def benchmark_ab_cmd(
    ctx: typer.Context,
    name: Annotated[str, typer.Option("--name", help="Benchmark definition name.")],
    baseline_ref: Annotated[str, typer.Option("--baseline-ref", help="Baseline Git ref.")],
    candidate_ref: Annotated[
        str, typer.Option("--candidate-ref", help="Candidate Git ref or `WORKTREE`.")
    ] = "WORKTREE",
    rounds: Annotated[
        int, typer.Option("--rounds", min=1, help="Number of interleaved A/B rounds.")
    ] = 5,
    seed: Annotated[int, typer.Option("--seed", help="Random seed for round ordering.")] = 42,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Run interleaved A/B measurements across two Git refs (or ref vs WORKTREE)."""
    import shutil
    from contextlib import ExitStack

    from caliper.benchmarking.ab import (
        build_interleaved_schedule,
        cleanup_stale_ab_worktrees,
        detached_ab_worktree,
        paired_bootstrap_ab,
        snapshot_worktree,
    )
    from caliper.execution import CommandRunner, ExecutionClassification
    from caliper.utils import generate_id, utc_now_iso

    state = get_ctx(ctx)
    if shutil.which("git") is None:
        typer.echo("git executable not found on PATH.", err=True)
        raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE))
    check_git = CommandRunner(state.project_root).run(["git", "rev-parse", "--show-toplevel"])
    if check_git.classification != ExecutionClassification.OK:
        typer.echo("Project root is not a Git repository.", err=True)
        raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE))

    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    defs = [
        (p, d)
        for p, d in _discover_definitions(state.project_root, cfg.storage.directory)
        if d.name == name
    ]
    if not defs:
        typer.echo(f"Benchmark definition {name!r} not found.", err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
    defn = defs[0][1]

    from caliper.storage import FileLock, LockTimeoutError

    caliper_dir = state.project_root / cfg.storage.directory
    caliper_dir.mkdir(parents=True, exist_ok=True)
    ab_lock = FileLock(caliper_dir / "cache" / "run.lock", timeout_seconds=0.05, poll_interval=0.01)
    try:
        ab_lock.acquire()
    except LockTimeoutError as exc:
        typer.echo("Another Caliper benchmark run holds the run lock.", err=True)
        raise typer.Exit(code=int(ExitCode.RUN_LOCK_HELD)) from exc

    cleanup_stale_ab_worktrees(state.project_root)
    ab_id = generate_id("ab")
    schedule = build_interleaved_schedule(rounds, seed=seed)
    a_samples: list[float] = []
    b_samples: list[float] = []
    ab_status = "completed"

    try:
        with ExitStack() as stack:
            dir_a = stack.enter_context(
                detached_ab_worktree(state.project_root, baseline_ref, ab_id=ab_id, side="A")
            )
            if candidate_ref == "WORKTREE":
                dir_b = stack.enter_context(
                    snapshot_worktree(state.project_root, ab_id=ab_id, side="B")
                )
            else:
                dir_b = stack.enter_context(
                    detached_ab_worktree(state.project_root, candidate_ref, ab_id=ab_id, side="B")
                )

            runner_a = CommandRunner(
                dir_a,
                default_timeout_seconds=float(
                    defn.timeout_seconds or cfg.benchmarking.timeout_seconds
                ),
            )
            runner_b = CommandRunner(
                dir_b,
                default_timeout_seconds=float(
                    defn.timeout_seconds or cfg.benchmarking.timeout_seconds
                ),
            )
            sides = {"A": (runner_a, dir_a, a_samples), "B": (runner_b, dir_b, b_samples)}

            setup_durations: dict[str, float] = {}
            if defn.setup_command:
                for side_key in ("A", "B"):
                    s_runner, s_dir, _ = sides[side_key]
                    s_res = s_runner.run(defn.setup_command, cwd=s_dir)
                    setup_durations[side_key] = round(s_res.duration_seconds, 4)
                    if s_res.classification != ExecutionClassification.OK:
                        typer.echo(
                            f"setup_command failed for side {side_key}: {s_res.stderr[-300:]}",
                            err=True,
                        )
                        raise typer.Exit(code=int(ExitCode.EXECUTION_FAILURE))

            import time as _time

            started_at_dt = None
            t_ab0 = _time.monotonic()
            from caliper.utils import utc_now as _utc_now

            started_at_dt = _utc_now()
            for _, first, second in schedule:
                for side_key in (first, second):
                    s_runner, s_dir, bucket = sides[side_key]
                    res = s_runner.run(defn.command, cwd=s_dir)
                    if res.classification != ExecutionClassification.OK:
                        typer.echo(
                            f"A/B run failed on side {side_key}: {res.stderr[-300:]}",
                            err=True,
                        )
                        raise typer.Exit(code=int(ExitCode.EXECUTION_FAILURE))
                    bucket.append(res.duration_seconds * 1000.0)
            ended_at_dt = _utc_now()
            total_ab_dur = _time.monotonic() - t_ab0
    except KeyboardInterrupt:
        from caliper.utils import utc_now as _utc_now

        ab_status = "interrupted"
        ended_at_dt = _utc_now()
        if "started_at_dt" not in locals() or started_at_dt is None:
            started_at_dt = ended_at_dt
        total_ab_dur = 0.0
    finally:
        ab_lock.release()

    def _resolve_sha(git_ref: str) -> str | None:
        if git_ref == "WORKTREE":
            sha_res = CommandRunner(state.project_root).run(["git", "rev-parse", "HEAD"])
        else:
            sha_res = CommandRunner(state.project_root).run(["git", "rev-parse", git_ref])
        return (
            sha_res.stdout.strip() if sha_res.classification == ExecutionClassification.OK else None
        )

    sha_a = _resolve_sha(baseline_ref)
    sha_b = _resolve_sha(candidate_ref)

    paired = (
        paired_bootstrap_ab(a_samples, b_samples, seed=seed)
        if (a_samples and b_samples and len(a_samples) == len(b_samples))
        else None
    )

    from caliper.benchmarking.models import (
        BenchmarkRun,
        MetricDirection,
        RawMetricSamples,
        SamplingPlan,
        SamplingValue,
    )
    from caliper.benchmarking.statistics import summarize_samples
    from caliper.environment import capture_environment_record

    storage = JsonStorage(caliper_dir)
    store = BenchmarkStore(storage)
    env_rec = capture_environment_record(state.project_root)
    project_id = resolve_project_id(state.project_root, cfg)
    ab_plan = SamplingPlan(
        warmup_iterations=SamplingValue(value=0, source="cli"),
        measurement_iterations=SamplingValue(value=rounds, source="cli"),
        minimum_samples=SamplingValue(
            value=min(rounds, cfg.benchmarking.minimum_samples), source="cli"
        ),
    )
    run_status = (
        BenchmarkStatus.INTERRUPTED if ab_status == "interrupted" else BenchmarkStatus.COMPLETED
    )

    def _persist_side(
        side_key: str,
        ref_label: str,
        resolved_sha: str | None,
        samples_ms: list[float],
    ) -> str:
        rid = generate_id("run")
        summary = summarize_samples(
            "duration_ms",
            "ms",
            samples_ms,
            direction=MetricDirection.LOWER_IS_BETTER,
        )
        raw = RawMetricSamples(
            benchmark_id=rid,
            metric="duration_ms",
            unit="ms",
            clock="monotonic_wall_clock",
            samples=samples_ms,
        )
        run = BenchmarkRun(
            id=rid,
            project_id=project_id,
            definition_name=defn.name,
            definition_fingerprint=defn.canonical_fingerprint(),
            status=run_status,
            sampling_plan=ab_plan,
            environment_id=env_rec.id,
            started_at=started_at_dt,
            ended_at=ended_at_dt,
            monotonic_duration_seconds=total_ab_dur,
            metric_refs={"duration_ms": f"benchmarks/raw/{rid}/duration_ms.json"},
            summaries={"duration_ms": summary},
            adapter_metadata={
                "resolved_sha": resolved_sha,
                "setup_duration_seconds": setup_durations.get(side_key),
                "ab_seed": seed,
            },
            ab_group_id=ab_id,
            side=side_key,  # type: ignore[arg-type]
            ref=ref_label,
        )
        store.save_run(run, {"duration_ms": raw}, env=env_rec)
        return rid

    run_a_id = _persist_side("A", baseline_ref, sha_a, a_samples)
    run_b_id = _persist_side("B", candidate_ref, sha_b, b_samples)

    record = {
        "schema_version": "1.0",
        "id": ab_id,
        "status": ab_status,
        "created_at": utc_now_iso(),
        "benchmark_name": name,
        "baseline_ref": baseline_ref,
        "candidate_ref": candidate_ref,
        "baseline_sha": sha_a,
        "candidate_sha": sha_b,
        "baseline_run_id": run_a_id,
        "candidate_run_id": run_b_id,
        "setup_durations": setup_durations,
        "rounds": rounds,
        "seed": seed,
        "schedule": schedule,
        "baseline_samples_ms": a_samples,
        "candidate_samples_ms": b_samples,
        "paired_result": paired,
    }
    ab_dir = caliper_dir / "ab"
    storage.write_json_atomic(ab_dir / f"{ab_id}.json", record)

    if ab_status == "interrupted":
        raise typer.Exit(code=int(ExitCode.EXECUTION_FAILURE))

    if json_out:
        emit_json({"schema": BENCHMARK_JSON_SCHEMA, "command": "benchmark.ab", "ab": record})
        return
    assert paired is not None
    typer.echo(
        f"A/B {ab_id} ({name}: {baseline_ref} vs {candidate_ref}, {rounds} rounds): "
        f"delta={paired['point_pct']}% (95% CI [{paired['lower_pct']}%, {paired['upper_pct']}%])"
    )
    typer.echo(f"  Runs: A={run_a_id}, B={run_b_id}")


@benchmark_app.command("leakcheck")
def benchmark_leakcheck_cmd(
    ctx: typer.Context,
    command: Annotated[
        list[str], typer.Argument(help="Command to launch and sample RSS memory growth for.")
    ],
    duration: Annotated[
        float, typer.Option("--duration", min=0.2, help="Sampling window in seconds.")
    ] = 5.0,
    interval: Annotated[
        float, typer.Option("--interval", min=0.05, help="Sample interval in seconds.")
    ] = 0.2,
    max_rss_bytes: Annotated[
        int | None,
        typer.Option(
            "--max-rss-bytes",
            min=1,
            help="Abort and kill process tree when RSS exceeds this byte ceiling.",
        ),
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Sample process RSS over time and classify sustained growth (I2)."""
    import time

    from caliper.analysis.leak_check import (
        analyze_memory_series,
        render_sparkline,
        sample_pid_rss_bytes,
    )
    from caliper.execution.runner import spawn_managed_process, terminate_managed_process

    state = get_ctx(ctx)
    proc = spawn_managed_process(command, cwd=state.project_root)
    samples: list[tuple[float, int]] = []
    limit_exceeded = False
    t0 = time.monotonic()
    try:
        while (time.monotonic() - t0) < duration:
            if proc.poll() is not None:
                break
            rss = sample_pid_rss_bytes(proc.pid)
            if rss is not None:
                samples.append((time.monotonic() - t0, rss))
                if max_rss_bytes is not None and rss > max_rss_bytes:
                    limit_exceeded = True
                    break
            time.sleep(interval)
    finally:
        terminate_managed_process(proc)

    result = analyze_memory_series(
        [t for t, _ in samples],
        [b for _, b in samples],
    )
    if limit_exceeded:
        result = {
            **result,
            "status": "memory_limit_exceeded",
            "max_rss_bytes": max_rss_bytes,
            "peak_rss_bytes": max(b for _, b in samples) if samples else None,
        }

    if json_out:
        emit_json(
            {
                "schema": BENCHMARK_JSON_SCHEMA,
                "command": "benchmark.leakcheck",
                "result": result,
                "sample_count": len(samples),
                "memory_limit_exceeded": limit_exceeded,
            }
        )
    else:
        spark = render_sparkline([float(b) for _, b in samples]) if samples else ""
        typer.echo(
            f"Leakcheck: {result.get('status')} "
            f"(samples={len(samples)}, slope={result.get('slope_bytes_per_sec')} B/s)"
        )
        if spark:
            typer.echo(f"  RSS: {spark}")
    if limit_exceeded:
        raise typer.Exit(code=int(ExitCode.EXECUTION_FAILURE))
