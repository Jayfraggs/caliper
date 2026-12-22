"""Read-only `caliper explain` and `caliper status` CLI commands (I3)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

import typer

from caliper import __version__
from caliper.cli.support import emit_json, get_ctx
from caliper.history import verify_history_chain
from caliper.models import ExitCode

EXPLAIN_SCHEMA = "caliper.explain/1"
STATUS_SCHEMA = "caliper.status/1"

EXIT_CODE_EXPLANATIONS: dict[int, tuple[str, str, str]] = {
    0: ("Success.", "Command completed without errors.", "No action needed."),
    1: ("General failure.", "An unexpected error occurred.", "Re-run with -v for details."),
    2: (
        "Invalid arguments or configuration.",
        "CLI flags, paths, or config.yaml failed validation.",
        "Check command flags and run `caliper validate`.",
    ),
    3: (
        "Execution failure.",
        "A benchmark or subprocess exited abnormally or timed out.",
        "Inspect stderr and run `caliper explain <run-id>`.",
    ),
    4: (
        "Regression detected.",
        "At least one metric crossed its failure threshold under the active policy.",
        "Run `caliper explain latest` and investigate the changed metric.",
    ),
    5: (
        "Validation or correctness failure.",
        "Stored records, history chain, or correctness tests failed validation.",
        "Run `caliper validate` and do not trust affected records until reviewed.",
    ),
    6: (
        "Inconclusive result.",
        "Insufficient evidence to assert a pass or regression (not a pass).",
        "Increase sample count, match environments, or review `caliper status`.",
    ),
    7: (
        "Safety blocked.",
        "Guardrails denied the action or required explicit approval.",
        "Review `docs/safety.md` and pass the scoped approval token only if intended.",
    ),
    8: (
        "Tool unavailable.",
        "A required external binary or optional extra is missing.",
        "Run `caliper doctor` to check installed capabilities.",
    ),
    9: (
        "Run lock held.",
        "Another Caliper benchmark session is currently holding the lock.",
        "Wait for the active run to finish before retrying.",
    ),
}


def explain_exit_code(code: int) -> dict[str, Any]:
    """Return deterministic `caliper.explain/1` payload for a Caliper exit code."""
    if code not in EXIT_CODE_EXPLANATIONS:
        return {
            "schema": EXPLAIN_SCHEMA,
            "summary": f"Unknown Caliper exit code {code}.",
            "reasons": [f"Exit code {code} is not in the standard 0-9 table."],
            "evidence": [f"exit_code={code}"],
            "what_would_change": [],
            "next_steps": ["Check `caliper --help` and docs/cli-reference.md."],
            "sources": ["caliper.models.ExitCode"],
        }
    summary, reason, next_step = EXIT_CODE_EXPLANATIONS[code]
    return {
        "schema": EXPLAIN_SCHEMA,
        "summary": f"Exit code {code}: {summary}",
        "reasons": [reason],
        "evidence": [f"exit_code={code}"],
        "what_would_change": [],
        "next_steps": [next_step],
        "sources": ["caliper.models.ExitCode"],
    }


def explain_regression_dict(rec: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic, traceable `caliper.explain/1` from a regression JSON dict."""
    cid = str(rec.get("comparison_id", "unknown"))
    verdict = str(rec.get("verdict", "INCONCLUSIVE"))
    metric = str(rec.get("metric", "unknown"))
    change = rec.get("change_interval") or {}
    pt = change.get("point_pct")
    lo = change.get("lower_pct")
    hi = change.get("upper_pct")
    env_status = str(rec.get("environment_status", "unknown"))
    raw_reasons = [str(r) for r in rec.get("reasons", [])]
    b_n = rec.get("baseline_sample_count")
    c_n = rec.get("candidate_sample_count")

    if verdict == "PASS":
        summary = f"{cid} ({metric}): PASS — evidence supports no regression beyond threshold."
    elif verdict == "WARNING":
        summary = f"{cid} ({metric}): WARNING — investigate potential slowdown."
    elif verdict == "FAIL":
        summary = f"{cid} ({metric}): FAIL — evidence indicates a regression above threshold."
    elif verdict == "BLOCKED":
        summary = f"{cid} ({metric}): BLOCKED — comparison could not proceed due to a gate."
    else:
        summary = (
            f"{cid} ({metric}): INCONCLUSIVE — insufficient evidence "
            "(this does not indicate the change is fine)."
        )

    reasons = list(raw_reasons)
    if pt is not None and lo is not None and hi is not None:
        reasons.insert(
            0,
            f"Median worsened by {pt}% (95% interval {lo}% to {hi}%).",
        )

    evidence = [f"verdict={verdict}", f"metric={metric}", f"environment_status={env_status}"]
    if b_n is not None and c_n is not None:
        evidence.append(f"samples=baseline:{b_n}, candidate:{c_n}")

    what_would_change: list[str] = []
    if env_status == "different":
        what_would_change.append(
            "Environment differs between baseline and candidate; compare on matching hardware."
        )
    if (isinstance(b_n, int) and b_n < 20) or (isinstance(c_n, int) and c_n < 20):
        what_would_change.append(
            f"At least 20 samples per side are recommended (baseline={b_n}, candidate={c_n})."
        )
    if verdict == "WARNING":
        what_would_change.append("Run a paired A/B check or profile diff to investigate further.")
    elif verdict == "FAIL":
        what_would_change.append(
            "Inspect the changed code path, run a profile diff, and verify correctness tests."
        )

    next_steps = [f"caliper report --kind comparison --id {cid}"]
    if verdict in {"WARNING", "FAIL"}:
        next_steps.append("caliper status")

    return {
        "schema": EXPLAIN_SCHEMA,
        "summary": summary,
        "reasons": reasons or [f"Recorded verdict is {verdict}."],
        "evidence": evidence,
        "what_would_change": what_would_change,
        "next_steps": next_steps,
        "sources": [cid],
    }


def explain_run_dict(run: dict[str, Any]) -> dict[str, Any]:
    """Build deterministic `caliper.explain/1` from a benchmark run JSON dict."""
    rid = str(run.get("id", "unknown"))
    status = str(run.get("status", "failed"))
    name = str(run.get("definition_name", "unknown"))
    flags = [
        str(f.get("code", "")) for f in run.get("reliability_flags", []) if isinstance(f, dict)
    ]

    status_notes = {
        "completed": f"Run {rid} ({name}) completed.",
        "insufficient_samples": (
            f"Run {rid} ({name}) collected too few samples for reliable statistics."
        ),
        "timed_out": f"Run {rid} ({name}) exceeded its timeout and was terminated.",
        "interrupted": f"Run {rid} ({name}) was interrupted before completion.",
        "correctness_failed": (
            f"Run {rid} ({name}) failed its correctness gate; timings are not accepted."
        ),
        "failed": f"Run {rid} ({name}) failed during execution.",
    }
    summary = status_notes.get(status, f"Run {rid} ({name}) ended with status={status}.")
    evidence = [f"run_id={rid}", f"status={status}"]
    if flags:
        evidence.append(f"reliability_flags={','.join(flags)}")

    what_would_change: list[str] = []
    if status == "insufficient_samples":
        what_would_change.append("Increase measurement_iterations and re-run.")
    elif status == "timed_out":
        what_would_change.append("Increase timeout_seconds or reduce benchmark workload size.")
    elif status == "correctness_failed":
        what_would_change.append("Fix the failing correctness command before benchmarking.")

    return {
        "schema": EXPLAIN_SCHEMA,
        "summary": summary,
        "reasons": [f"Recorded run status is {status}."],
        "evidence": evidence,
        "what_would_change": what_would_change,
        "next_steps": [f"caliper benchmark show {rid}"],
        "sources": [rid],
    }


def _parse_iso_age_days(iso_ts: str | None) -> float | None:
    if not iso_ts:
        return None
    try:
        dt = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return max(0.0, (datetime.now(UTC) - dt).total_seconds() / 86400.0)
    except ValueError:
        return None


def build_status_report(
    project_root: Path,
    *,
    stale_baseline_days: int = 30,
) -> dict[str, Any]:
    """Build read-only `caliper.status/1` project health summary and ordered attention list."""
    cal_dir = project_root / ".caliper"
    attention: list[dict[str, str]] = []
    latest_runs: dict[str, dict[str, Any]] = {}
    baselines: list[dict[str, Any]] = []
    verdicts: list[dict[str, Any]] = []
    parse_errors: list[str] = []

    runs_dir = cal_dir / "benchmarks" / "runs"
    if runs_dir.is_dir():
        for p in sorted(runs_dir.glob("*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                name = str(rec.get("definition_name", p.stem))
                latest_runs[name] = {
                    "id": rec.get("id", p.stem),
                    "status": rec.get("status", "unknown"),
                    "started_at": rec.get("started_at"),
                }
            except (OSError, json.JSONDecodeError) as exc:
                parse_errors.append(f"{p.name}: {exc}")

    for name, info in sorted(latest_runs.items()):
        if info["status"] in {"failed", "interrupted", "timed_out", "correctness_failed"}:
            attention.append(
                {
                    "kind": "run_issue",
                    "target": name,
                    "message": f"Latest run {info['id']} has status={info['status']}.",
                }
            )

    bl_root = cal_dir / "baselines"
    if bl_root.is_dir():
        for p in sorted(bl_root.rglob("*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                age = _parse_iso_age_days(rec.get("created_at"))
                baselines.append(
                    {
                        "id": rec.get("id", p.stem),
                        "benchmark_name": rec.get("benchmark_name"),
                        "label": rec.get("label"),
                        "age_days": round(age, 1) if age is not None else None,
                    }
                )
                if age is not None and age > stale_baseline_days:
                    attention.append(
                        {
                            "kind": "stale_baseline",
                            "target": str(rec.get("benchmark_name") or p.stem),
                            "message": (
                                f"Baseline {rec.get('id', p.stem)} is {age:.1f} days old "
                                f"(> {stale_baseline_days}d)."
                            ),
                        }
                    )
            except (OSError, json.JSONDecodeError) as exc:
                parse_errors.append(f"{p.name}: {exc}")

    reg_dir = cal_dir / "regressions"
    if reg_dir.is_dir():
        for p in sorted(reg_dir.glob("cmp-*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
                v = str(rec.get("verdict", "UNKNOWN"))
                verdicts.append(
                    {
                        "comparison_id": rec.get("comparison_id", p.stem),
                        "metric": rec.get("metric"),
                        "verdict": v,
                    }
                )
                if v in {"FAIL", "WARNING", "INCONCLUSIVE"}:
                    attention.append(
                        {
                            "kind": "regression_verdict",
                            "target": str(rec.get("comparison_id", p.stem)),
                            "message": f"Comparison {rec.get('comparison_id', p.stem)} is {v}.",
                        }
                    )
            except (OSError, json.JSONDecodeError) as exc:
                parse_errors.append(f"{p.name}: {exc}")

    history_path = cal_dir / "history" / "events.jsonl"
    if history_path.is_file():
        chain = verify_history_chain(history_path, project_root=cal_dir)
        if not chain["ok"]:
            attention.append(
                {
                    "kind": "history_integrity",
                    "target": "history/events.jsonl",
                    "message": (
                        f"History verification reported {len(chain['breaks'])} break(s): "
                        f"{chain['breaks'][0]['message']}"
                    ),
                }
            )

    return {
        "schema": STATUS_SCHEMA,
        "caliper_version": __version__,
        "project_root": str(project_root),
        "initialized": cal_dir.is_dir(),
        "benchmarks": latest_runs,
        "baselines": baselines,
        "verdicts": verdicts,
        "parse_errors": parse_errors,
        "attention": attention,
    }


def explain_cmd(
    ctx: typer.Context,
    target: Annotated[
        str | None, typer.Argument(help="Comparison ID, run ID, or `latest`.")
    ] = None,
    exit_code: Annotated[
        int | None, typer.Option("--exit-code", help="Explain a Caliper exit code (0-9).")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Deterministically explain a verdict, run, or exit code from stored fields."""
    state = get_ctx(ctx)
    if exit_code is not None:
        payload = explain_exit_code(exit_code)
    else:
        cal_dir = state.project_root / ".caliper"
        key = target or "latest"
        found: dict[str, Any] | None = None

        reg_dir = cal_dir / "regressions"
        if key == "latest" and reg_dir.is_dir():
            files = sorted(reg_dir.glob("cmp-*.json"))
            if files:
                found = explain_regression_dict(json.loads(files[-1].read_text(encoding="utf-8")))
        elif key.startswith("cmp-") and (reg_dir / f"{key}.json").is_file():
            found = explain_regression_dict(
                json.loads((reg_dir / f"{key}.json").read_text(encoding="utf-8"))
            )
        else:
            run_file = cal_dir / "benchmarks" / "runs" / f"{key}.json"
            if run_file.is_file():
                found = explain_run_dict(json.loads(run_file.read_text(encoding="utf-8")))

        if found is None:
            typer.echo(f"No stored record found for {key!r}.", err=True)
            raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))
        payload = found

    if json_out:
        emit_json(payload)
        return

    typer.echo(payload["summary"])
    for r in payload["reasons"]:
        typer.echo(f"  Why: {r}")
    if payload["evidence"]:
        typer.echo(f"  Evidence: {'; '.join(payload['evidence'])}")
    for w in payload["what_would_change"]:
        typer.echo(f"  What would change: {w}")
    for n in payload["next_steps"]:
        typer.echo(f"  Next: {n}")


def status_cmd(
    ctx: typer.Context,
    strict: Annotated[
        bool, typer.Option("--strict", help="Exit 6 when the attention list is non-empty.")
    ] = False,
    stale_baseline_days: Annotated[
        int, typer.Option("--stale-baseline-days", min=1, help="Stale baseline cutoff in days.")
    ] = 30,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show a fast, read-only project health summary and attention list."""
    state = get_ctx(ctx)
    report = build_status_report(state.project_root, stale_baseline_days=stale_baseline_days)

    if json_out:
        emit_json(report)
    else:
        typer.echo(f"Caliper {report['caliper_version']} — status for {report['project_root']}")
        if not report["initialized"]:
            typer.echo("  Project not initialized (no `.caliper/` directory).")
        else:
            typer.echo(
                f"  Benchmarks: {len(report['benchmarks'])} | "
                f"Baselines: {len(report['baselines'])} | "
                f"Verdicts: {len(report['verdicts'])}"
            )
        if report["attention"]:
            typer.echo("Attention:")
            for item in report["attention"]:
                typer.echo(f"  - [{item['kind']}] {item['message']}")
        else:
            typer.echo("Attention: none.")

    if strict and report["attention"]:
        raise typer.Exit(code=int(ExitCode.INCONCLUSIVE))
