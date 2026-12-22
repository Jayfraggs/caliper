"""Read-only `caliper review`: evidence-backed performance review of a Git diff (I4)."""

from __future__ import annotations

import contextlib
import json
import shutil
from pathlib import Path
from typing import Annotated, Any

import typer
import yaml

from caliper.cli.support import emit_json, get_ctx
from caliper.execution import CommandRunner, ExecutionClassification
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
    res = CommandRunner(repo_root).run(["git", *args])
    if res.classification != ExecutionClassification.OK:
        raise GitUnavailableError(res.stderr.strip() or f"git {' '.join(args)} failed.")
    return res.stdout


def _match_location(location: str | None, changed_set: set[str]) -> bool:
    if not location:
        return False
    norm = _posix_rel(location.split(":", 1)[0])
    return any(
        norm == ch or norm.endswith("/" + ch) or ch.endswith("/" + norm) for ch in changed_set
    )


def _extract_local_imports(file_path: Path, project_root: Path) -> set[str]:
    """Return POSIX project-relative file paths statically imported by `file_path`."""
    import ast
    import re

    out: set[str] = set()
    try:
        src = file_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return out

    if file_path.suffix == ".py":
        try:
            tree = ast.parse(src, filename=str(file_path))
        except SyntaxError:
            return out
        pkg_dir = file_path.parent
        candidates: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    candidates.append(alias.name.replace(".", "/"))
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.level > 0:
                    base = pkg_dir
                    for _ in range(node.level - 1):
                        base = base.parent
                    rel_mod = base / node.module.replace(".", "/")
                    for suffix in (".py", "/__init__.py"):
                        p = Path(str(rel_mod) + suffix)
                        if p.is_file():
                            with contextlib.suppress(ValueError):
                                out.add(p.resolve().relative_to(project_root.resolve()).as_posix())
                else:
                    candidates.append(node.module.replace(".", "/"))
        search_roots = (project_root, project_root / "src")
        for cand in candidates:
            for root in search_roots:
                for suffix in (".py", "/__init__.py"):
                    p = root / (cand + suffix)
                    if p.is_file():
                        with contextlib.suppress(ValueError):
                            out.add(p.resolve().relative_to(project_root.resolve()).as_posix())
    elif file_path.suffix in {".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"}:
        for m in re.finditer(r"""(?:from|require\()\s*['"](\.[^'"]+)['"]""", src):
            raw_rel = m.group(1)
            base = (file_path.parent / raw_rel).resolve()
            for suffix in ("", ".js", ".mjs", ".ts", ".mts", "/index.js", "/index.ts"):
                p = Path(str(base) + suffix)
                if p.is_file():
                    with contextlib.suppress(ValueError):
                        out.add(p.relative_to(project_root.resolve()).as_posix())
    return out


def _find_transitive_benchmark_hits(
    project_root: Path,
    entry_files: list[Path],
    changed_set: set[str],
    *,
    max_depth: int = 3,
    max_visited: int = 400,
) -> list[tuple[str, str]]:
    """BFS up to `max_depth` returning `(changed_file, dep_chain)` pairs."""
    from collections import deque

    hits: list[tuple[str, str]] = []
    seen_hits: set[str] = set()
    root_resolved = project_root.resolve()
    for entry in entry_files:
        try:
            entry_rel = entry.resolve().relative_to(root_resolved).as_posix()
        except ValueError:
            continue
        q: deque[tuple[str, int, list[str]]] = deque([(entry_rel, 0, [entry_rel])])
        visited: set[str] = {entry_rel}
        while q and len(visited) <= max_visited:
            cur_rel, depth, trail = q.popleft()
            if depth >= max_depth:
                continue
            for nxt in sorted(_extract_local_imports(root_resolved / cur_rel, root_resolved)):
                if nxt in visited:
                    continue
                visited.add(nxt)
                nxt_trail = [*trail, nxt]
                if nxt in changed_set and nxt not in seen_hits:
                    seen_hits.add(nxt)
                    hits.append((nxt, " -> ".join(nxt_trail)))
                q.append((nxt, depth + 1, nxt_trail))
    return hits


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

    # 2. Benchmark definition direct & transitive import references
    defs_dir = cal_dir / "benchmarks" / "definitions"
    if defs_dir.is_dir():
        for p in sorted(defs_dir.glob("*.yaml")):
            try:
                defn = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError):
                continue
            bname = str(defn.get("name", p.stem))
            cmd_tokens = [str(a) for a in defn.get("command", [])]
            cmd_blob = " ".join(cmd_tokens)
            inputs_blob = " ".join(
                str(i.get("path", "")) for i in defn.get("inputs", []) if isinstance(i, dict)
            )
            haystack = f"{cmd_blob} {inputs_blob}".replace("\\", "/")
            direct_hits: set[str] = set()
            for ch in changed_files:
                if ch in haystack or Path(ch).name in haystack:
                    direct_hits.add(ch)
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
            entry_files = [
                (project_root / tok)
                for tok in cmd_tokens
                if Path(tok).suffix in {".py", ".js", ".mjs", ".cjs", ".ts", ".mts", ".cts"}
                and (project_root / tok).is_file()
            ]
            if entry_files:
                for trans_file, chain in _find_transitive_benchmark_hits(
                    project_root, entry_files, changed_set - direct_hits
                ):
                    items.append(
                        {
                            "kind": "benchmark_transitive_reference",
                            "label": "heuristic",
                            "file": trans_file,
                            "source_ids": [bname],
                            "summary": (
                                f"Benchmark `{bname}` transitively imports `{trans_file}` "
                                f"via `{chain}`."
                            ),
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
            dec = exp.get("decision")
            dec_reason = exp.get("decision_reason")
            for raw_f in exp.get("changed_files", []):
                norm_f = _posix_rel(str(raw_f))
                if norm_f in changed_set:
                    exp_summary = (
                        f"Earlier experiment {eid} touched `{norm_f}` "
                        f"(state={exp.get('state', 'unknown')}"
                        + (f", decision={dec}" if dec else "")
                        + (f": {dec_reason}" if dec_reason else "")
                        + ")."
                    )
                    evidenced_files.add(norm_f)
                    items.append(
                        {
                            "kind": "experiment_history",
                            "label": "evidence",
                            "file": norm_f,
                            "source_ids": [eid],
                            "summary": exp_summary,
                            "next_command": f"caliper optimise show {eid}",
                        }
                    )

    # 3b. Latest regression verdicts for referenced benchmarks (evidence)
    reg_dir = cal_dir / "regressions"
    bench_refs = {it["source_ids"][0] for it in items if it["kind"] == "benchmark_reference"}
    if bench_refs and reg_dir.is_dir():
        latest_verdicts: dict[str, dict[str, Any]] = {}
        for p in sorted(reg_dir.glob("cmp-*.json")):
            try:
                rec = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            bname = str(rec.get("benchmark") or "")
            if bname in bench_refs:
                latest_verdicts[bname] = rec
        for bname, rec in sorted(latest_verdicts.items()):
            cid = str(rec.get("comparison_id", "unknown"))
            verdict = str(rec.get("verdict", "UNKNOWN"))
            items.append(
                {
                    "kind": "regression_verdict",
                    "label": "evidence",
                    "file": "",
                    "source_ids": [cid, bname],
                    "summary": f"Latest regression verdict for `{bname}` is {verdict} ({cid}).",
                    "next_command": f"caliper explain {cid}",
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

    items.sort(key=lambda it: (0 if it["label"] == "evidence" else 1, it["kind"], it["file"]))
    no_evidence_files = [f for f in changed_files if f not in evidenced_files]
    evidence_count = sum(1 for it in items if it["label"] == "evidence")
    heuristic_count = sum(1 for it in items if it["label"] == "heuristic")

    return {
        "schema": REVIEW_SCHEMA,
        "read_only": True,
        "base": base_ref,
        "head": head,
        "truncated": truncated,
        "summary": {
            "files_changed": len(entries),
            "evidence_items": evidence_count,
            "heuristic_items": heuristic_count,
            "no_evidence_files": len(no_evidence_files),
            "risk_tier": risk_tier.value,
        },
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
