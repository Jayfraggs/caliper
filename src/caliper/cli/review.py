"""Read-only `caliper review`: evidence-backed performance review of a Git diff (I4)."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from caliper.cli.support import emit_json, get_ctx
from caliper.experiments.risk import inspect_diff_escalations
from caliper.models import ExitCode
from caliper.safety.policy import RiskTier

REVIEW_SCHEMA = "caliper.review/1"
_MAX_DIFF_BYTES = 131_072


class GitUnavailableError(RuntimeError):
    """Raised when Git is unavailable or project_root is not a Git repository (exit 8)."""


def _posix_rel(path_str: str) -> str:
    return path_str.replace("\\", "/").lstrip("./")


def parse_name_status(raw: str) -> list[dict[str, str]]:
    """Parse `git diff --name-status -M` output into normalized POSIX entries."""
    entries: list[dict[str, str]] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0].strip()
        if status.startswith("R") and len(parts) >= 3:
            entries.append(
                {
                    "status": "R",
                    "old_path": _posix_rel(parts[1]),
                    "path": _posix_rel(parts[2]),
                }
            )
        else:
            entries.append({"status": status[:1], "path": _posix_rel(parts[1])})
    return entries


def _git_output(repo_root: Path, args: list[str]) -> str:
    if shutil.which("git") is None:
        raise GitUnavailableError("git executable not found on PATH.")
    res = subprocess.run(
        ["git", *args],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise GitUnavailableError(res.stderr.strip() or f"git {' '.join(args)} failed.")
    return res.stdout


def _match_location(location: str | None, changed_set: set[str]) -> bool:
    if not location:
        return False
    norm = _posix_rel(location.split(":", 1)[0])
    return any(
        norm == ch or norm.endswith("/" + ch) or ch.endswith("/" + norm) for ch in changed_set
    )


def build_review_report(
    project_root: Path,
    *,
    base: str | None = None,
    head: str = "WORKTREE",
    max_files: int = 200,
) -> dict[str, Any]:
    """Inspect a Git diff read-only and join stored Caliper evidence and heuristics."""
    _git_output(project_root, ["rev-parse", "--show-toplevel"])

    base_ref = base or "HEAD"
    diff_args = ["diff", "--name-status", "-M", base_ref]
    patch_args = ["diff", "-U0", base_ref]
    if head != "WORKTREE":
        diff_args.append(head)
        patch_args.append(head)

    entries = parse_name_status(_git_output(project_root, diff_args))
    truncated = False
    if len(entries) > max_files:
        entries = entries[:max_files]
        truncated = True

    diff_text = _git_output(project_root, patch_args)
    if len(diff_text.encode("utf-8")) > _MAX_DIFF_BYTES:
        diff_text = diff_text[:_MAX_DIFF_BYTES]
        truncated = True

    changed_files = sorted({e["path"] for e in entries})
    changed_set = set(changed_files)
    evidenced_files: set[str] = set()
    items: list[dict[str, Any]] = []

    cal_dir = project_root / ".caliper"

    # 1. Profile hotspot overlaps (evidence)
    prof_dir = cal_dir / "profiles"
    if prof_dir.is_dir():
        for p in sorted(prof_dir.glob("*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            pid = str(rec.get("id", p.stem))
            for fn in rec.get("top_functions", []):
                loc = fn.get("location")
                if _match_location(loc, changed_set):
                    matched_file = next(
                        (ch for ch in changed_files if _match_location(loc, {ch})),
                        str(loc),
                    )
                    evidenced_files.add(matched_file)
                    items.append(
                        {
                            "kind": "profile_hotspot",
                            "label": "evidence",
                            "file": matched_file,
                            "source_ids": [pid],
                            "summary": (
                                f"Touches profiled function `{fn.get('name', '?')}` "
                                f"recorded in {pid}."
                            ),
                            "next_command": f"caliper explain {pid}",
                        }
                    )

    # 2. Benchmark definition direct references (evidence)
    defs_dir = cal_dir / "benchmarks" / "definitions"
    if defs_dir.is_dir():
        for p in sorted(defs_dir.glob("*.yaml")):
            try:
                defn = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                continue
            bname = str(defn.get("name", p.stem))
            cmd_blob = " ".join(str(a) for a in defn.get("command", []))
            inputs_blob = " ".join(
                str(i.get("path", "")) for i in defn.get("inputs", []) if isinstance(i, dict)
            )
            haystack = f"{cmd_blob} {inputs_blob}".replace("\\", "/")
            for ch in changed_files:
                if ch in haystack or Path(ch).name in haystack:
                    evidenced_files.add(ch)
                    items.append(
                        {
                            "kind": "benchmark_reference",
                            "label": "evidence",
                            "file": ch,
                            "source_ids": [bname],
                            "summary": f"Benchmark `{bname}` references `{ch}`.",
                            "next_command": f"caliper benchmark --name {bname}",
                        }
                    )

    # 3. Prior experiments touching the same files (evidence)
    exp_dir = cal_dir / "experiments"
    if exp_dir.is_dir():
        for p in sorted(exp_dir.glob("*.json")):
            try:
                exp = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            eid = str(exp.get("id", p.stem))
            for raw_f in exp.get("changed_files", []):
                norm_f = _posix_rel(str(raw_f))
                if norm_f in changed_set:
                    evidenced_files.add(norm_f)
                    items.append(
                        {
                            "kind": "experiment_history",
                            "label": "evidence",
                            "file": norm_f,
                            "source_ids": [eid],
                            "summary": (
                                f"Earlier experiment {eid} touched `{norm_f}` "
                                f"(state={exp.get('state', 'unknown')})."
                            ),
                            "next_command": f"caliper optimise show {eid}",
                        }
                    )

    # 4. Conservative risk signals (reusing experiments.risk)
    risk_tier, risk_flags, risk_warnings = inspect_diff_escalations(changed_files, diff_text)
    for flag in risk_flags:
        items.append(
            {
                "kind": "risk_signal",
                "label": "heuristic",
                "file": flag.split(":", 1)[-1] if ":" in flag else "",
                "source_ids": ["experiments.risk"],
                "summary": f"Risk signal: {flag}",
                "next_command": "caliper status",
            }
        )

    no_evidence_files = [f for f in changed_files if f not in evidenced_files]

    return {
        "schema": REVIEW_SCHEMA,
        "read_only": True,
        "base": base_ref,
        "head": head,
        "truncated": truncated,
        "changed_files": entries,
        "risk_tier": risk_tier.value,
        "risk_flags": risk_flags,
        "risk_warnings": risk_warnings,
        "items": items,
        "no_evidence_files": no_evidence_files,
        "note": (
            "Informational only: stored evidence and heuristics are separated; "
            "this review never predicts runtime speed or regression."
        ),
    }


def review_cmd(
    ctx: typer.Context,
    base: Annotated[str | None, typer.Option("--base", help="Base Git ref (default HEAD).")] = None,
    head: Annotated[str, typer.Option("--head", help="Head Git ref or `WORKTREE`.")] = "WORKTREE",
    fail_on_risk: Annotated[
        str | None, typer.Option("--fail-on-risk", help="Pass `red` to exit 7 on RED risk signals.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Review a Git diff against stored Caliper profiles, benchmarks, and history."""
    state = get_ctx(ctx)
    try:
        report = build_review_report(state.project_root, base=base, head=head)
    except GitUnavailableError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.TOOL_UNAVAILABLE)) from exc

    if json_out:
        emit_json(report)
    else:
        typer.echo(
            f"Review ({report['base']}..{report['head']}): "
            f"{len(report['changed_files'])} file(s), "
            f"{len(report['items'])} item(s), risk={report['risk_tier']}"
        )
        if report["truncated"]:
            typer.echo("  [truncated] Diff exceeded display/file cap.")
        for item in report["items"]:
            typer.echo(f"  [{item['label']}] {item['summary']} -> {item['next_command']}")
        if report["no_evidence_files"]:
            typer.echo(f"  No stored evidence for: {', '.join(report['no_evidence_files'])}")

    if (
        fail_on_risk is not None
        and fail_on_risk.lower() == "red"
        and report["risk_tier"] == RiskTier.RED.value
    ):
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED))
