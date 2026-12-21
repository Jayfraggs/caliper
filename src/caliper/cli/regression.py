"""`caliper compare` and `caliper regression` CLI commands (L9)."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from caliper.benchmarking import (
    BenchmarkDefinition,
    BenchmarkExecutor,
    BenchmarkRun,
    BenchmarkStore,
    load_definition,
)
from caliper.cli.support import (
    REGRESSION_JSON_SCHEMA,
    emit_json,
    get_ctx,
    load_project_config_or_exit,
    resolve_project_id,
)
from caliper.config import CaliperConfig
from caliper.environment import EnvironmentComparison, EnvironmentRecord, compare_environments
from caliper.models import ExitCode
from caliper.regression import (
    BudgetsFile,
    RegressionPolicy,
    RegressionResult,
    aggregate_exit_code,
    evaluate_regression,
    load_budgets,
    load_budgets_if_present,
    resolve_budget,
    save_regression_result,
)
from caliper.storage import JsonStorage, StorageError


def _load_env_comparison(
    store: BenchmarkStore,
    run_a: BenchmarkRun,
    run_b: BenchmarkRun,
) -> EnvironmentComparison | None:
    path_a = store.env_path(run_a.environment_id)
    path_b = store.env_path(run_b.environment_id)
    if not path_a.is_file() or not path_b.is_file():
        return None
    env_a = EnvironmentRecord.model_validate(store.storage.read_json(path_a))
    env_b = EnvironmentRecord.model_validate(store.storage.read_json(path_b))
    return compare_environments(env_a, env_b)


def _load_raw_samples(store: BenchmarkStore, run: BenchmarkRun, metric: str) -> list[float]:
    try:
        return list(store.get_raw(run.id, metric).samples)
    except StorageError:
        return []


def _parse_policy(
    raw_policy: str | None, cfg: CaliperConfig, *, json_out: bool
) -> RegressionPolicy:
    value = raw_policy if raw_policy is not None else cfg.regression.default_policy
    try:
        return RegressionPolicy(value)
    except ValueError as exc:
        msg = f"Invalid regression policy '{value}'. Expected one of: warning, fail, strict."
        if json_out:
            emit_json({"schema": REGRESSION_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc


def _load_budgets_or_exit(
    project_root: Path,
    budget_path: Path | None,
    *,
    json_out: bool,
) -> BudgetsFile:
    try:
        if budget_path is not None:
            return load_budgets(budget_path)
        return load_budgets_if_present(project_root)
    except (FileNotFoundError, ValueError) as exc:
        if json_out:
            emit_json({"schema": REGRESSION_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc


def _evaluate_pair(
    store: BenchmarkStore,
    cfg: CaliperConfig,
    budgets: BudgetsFile,
    baseline_run: BenchmarkRun,
    candidate_run: BenchmarkRun,
    metrics: list[str],
) -> list[RegressionResult]:
    env_cmp = _load_env_comparison(store, baseline_run, candidate_run)
    results: list[RegressionResult] = []
    for metric_name in metrics:
        base_samples = _load_raw_samples(store, baseline_run, metric_name)
        cand_samples = _load_raw_samples(store, candidate_run, metric_name)
        budget = resolve_budget(budgets, candidate_run.definition_name, metric_name)
        res = evaluate_regression(
            baseline_run,
            candidate_run,
            metric_name,
            base_samples,
            cand_samples,
            budget=budget,
            env_comparison=env_cmp,
            compare_environment=cfg.regression.compare_environment,
            require_correctness_tests=cfg.regression.require_correctness_tests,
            confidence_level=cfg.analysis.confidence_level,
            minimum_samples=cfg.analysis.minimum_samples,
        )
        results.append(res)
    return results


_ENV_LABELS = {
    "identical": "Equivalent",
    "compatible": "Comparable with warnings",
    "different": "Materially different",
    "unknown": "Unknown",
}


def _echo_results(results: list[RegressionResult]) -> None:
    if not results:
        typer.echo("No regression comparisons evaluated.")
        return
    for r in results:
        pct_str = f"{r.worsening_pct:+.2f}%" if r.worsening_pct is not None else "n/a"
        ci_str = (
            f" [{r.interval.lower_pct:+.2f}%, {r.interval.upper_pct:+.2f}%]"
            if r.interval is not None
            else ""
        )
        env_label = _ENV_LABELS.get(r.environment_comparability, r.environment_comparability)
        typer.echo(
            f"[{r.verdict.value}] {r.benchmark} ({r.metric}): "
            f"worsening={pct_str}{ci_str} confidence={r.confidence.value} "
            f"env={env_label} comparison_id={r.comparison_id}"
        )
        for reason in r.reasons:
            typer.echo(f"  - {reason}")


def compare_cmd(
    ctx: typer.Context,
    baseline: Annotated[
        str,
        typer.Option("--baseline", help="Baseline run ID, baseline ID, label, or latest."),
    ],
    candidate: Annotated[
        str,
        typer.Option("--candidate", help="Candidate run ID, baseline ID, label, or latest."),
    ],
    benchmark: Annotated[
        str | None,
        typer.Option("--benchmark", help="Benchmark name to disambiguate labels or 'latest'."),
    ] = None,
    metric: Annotated[
        str | None, typer.Option("--metric", help="Specific metric to compare.")
    ] = None,
    budget: Annotated[
        Path | None, typer.Option("--budget", help="Path to budgets YAML file.")
    ] = None,
    policy: Annotated[
        str | None, typer.Option("--policy", help="Regression policy: warning, fail, strict.")
    ] = None,
    no_save: Annotated[
        bool, typer.Option("--no-save", help="Evaluate without persisting regression records.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Compare a candidate benchmark run against a baseline run."""
    state = get_ctx(ctx)
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    parsed_policy = _parse_policy(policy, cfg, json_out=json_out)
    budgets = _load_budgets_or_exit(state.project_root, budget, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    project_id = resolve_project_id(state.project_root, cfg)

    try:
        base_run = store.resolve_run_or_baseline(baseline, benchmark_name=benchmark)
        cand_run = store.resolve_run_or_baseline(
            candidate, benchmark_name=benchmark or base_run.definition_name
        )
    except StorageError as exc:
        if json_out:
            emit_json({"schema": REGRESSION_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    metrics = (
        [metric]
        if metric is not None
        else sorted(set(base_run.summaries) | set(cand_run.summaries))
    )
    if not metrics:
        metrics = ["duration_ms"]

    results = _evaluate_pair(store, cfg, budgets, base_run, cand_run, metrics)
    if not no_save:
        for r in results:
            save_regression_result(store.storage, r, project_id=project_id)
    exit_code = aggregate_exit_code(results, parsed_policy)

    if json_out:
        emit_json(
            {
                "schema": REGRESSION_JSON_SCHEMA,
                "command": "compare",
                "policy": parsed_policy.value,
                "exit_code": int(exit_code),
                "results": [r.model_dump(mode="json") for r in results],
            }
        )
    elif not state.quiet:
        _echo_results(results)

    if exit_code != ExitCode.SUCCESS:
        raise typer.Exit(code=int(exit_code))


def _discover_definitions(
    project_root: Path, caliper_dir_name: str, suite: str | None
) -> list[BenchmarkDefinition]:
    defs_dir = project_root / caliper_dir_name / "benchmarks" / "definitions"
    if not defs_dir.is_dir():
        return []
    out: list[BenchmarkDefinition] = []
    for p in sorted(defs_dir.glob("*.yaml")) + sorted(defs_dir.glob("*.yml")):
        defn = load_definition(p)
        if suite is None or suite in defn.suite:
            out.append(defn)
    return out


def regression_cmd(
    ctx: typer.Context,
    suite: Annotated[
        str | None, typer.Option("--suite", help="Filter benchmarks by suite.")
    ] = None,
    benchmark: Annotated[
        str | None, typer.Option("--benchmark", help="Evaluate a single benchmark name.")
    ] = None,
    all_benchmarks: Annotated[
        bool,
        typer.Option("--all", help="Evaluate every benchmark with a baseline (default)."),
    ] = False,
    policy: Annotated[
        str | None, typer.Option("--policy", help="Regression policy: warning, fail, strict.")
    ] = None,
    strict: Annotated[
        bool, typer.Option("--strict", help="Shorthand for --policy strict.")
    ] = False,
    budget: Annotated[
        Path | None, typer.Option("--budget", help="Path to budgets YAML file.")
    ] = None,
    run_benchmarks: Annotated[
        bool, typer.Option("--run", help="Execute benchmarks before evaluating regressions.")
    ] = False,
    no_save: Annotated[
        bool, typer.Option("--no-save", help="Evaluate without persisting regression records.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Evaluate regressions against stored baselines (never runs benchmarks unless --run is set)."""
    state = get_ctx(ctx)
    if all_benchmarks and benchmark is not None:
        msg = "Conflicting options: --all cannot be combined with --benchmark."
        if json_out:
            emit_json({"schema": REGRESSION_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
    if strict and policy is not None and policy != "strict":
        msg = f"Conflicting options: --strict cannot be combined with --policy {policy!r}."
        if json_out:
            emit_json({"schema": REGRESSION_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
    effective_policy = "strict" if strict else policy
    cfg = load_project_config_or_exit(state.project_root, json_out=json_out)
    parsed_policy = _parse_policy(effective_policy, cfg, json_out=json_out)
    budgets = _load_budgets_or_exit(state.project_root, budget, json_out=json_out)
    store = BenchmarkStore(JsonStorage(state.project_root / cfg.storage.directory))
    project_id = resolve_project_id(state.project_root, cfg)

    definitions = _discover_definitions(state.project_root, cfg.storage.directory, suite)
    if benchmark is not None:
        definitions = [d for d in definitions if d.name == benchmark]
    if run_benchmarks and definitions:
        executor = BenchmarkExecutor(state.project_root, cfg)
        for defn in definitions:
            executor.run_definition(defn, project_id=project_id)

    # Determine benchmark names to evaluate
    if benchmark is not None:
        bench_names = [benchmark]
    elif suite is not None:
        bench_names = [d.name for d in definitions]
    else:
        baselines_dir = store.storage.root / "baselines"
        bench_names = (
            sorted(p.name for p in baselines_dir.iterdir() if p.is_dir())
            if baselines_dir.is_dir()
            else []
        )

    results: list[RegressionResult] = []
    for name in bench_names:
        baseline_rec = store.get_current_baseline(name)
        if baseline_rec is None:
            continue
        latest = store.latest_run(name, completed_only=True)
        if latest is None:
            continue
        base_run = store.get_run(baseline_rec.benchmark_id)
        metrics = sorted(set(base_run.summaries) | set(latest.summaries)) or ["duration_ms"]
        results.extend(_evaluate_pair(store, cfg, budgets, base_run, latest, metrics))

    if not no_save:
        for r in results:
            save_regression_result(store.storage, r, project_id=project_id)

    exit_code = aggregate_exit_code(results, parsed_policy)

    if json_out:
        emit_json(
            {
                "schema": REGRESSION_JSON_SCHEMA,
                "command": "regression",
                "policy": parsed_policy.value,
                "ran_benchmarks": run_benchmarks,
                "exit_code": int(exit_code),
                "results": [r.model_dump(mode="json") for r in results],
            }
        )
    elif not state.quiet:
        _echo_results(results)

    if exit_code != ExitCode.SUCCESS:
        raise typer.Exit(code=int(exit_code))
