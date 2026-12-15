"""Graceful Git repository inspection via CommandRunner (L4)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from caliper.execution import CommandRunner, ExecutionClassification, find_executable


def inspect_git(project_root: Path) -> dict[str, Any]:
    """Inspect Git state without assuming git exists or project_root is a repo."""
    if find_executable("git") is None:
        return {
            "available": False,
            "is_repo": False,
            "reason": "git executable not found on PATH",
        }

    runner = CommandRunner(project_root, default_timeout_seconds=2.0)
    top = runner.run(["git", "rev-parse", "--show-toplevel"], timeout_seconds=2.0)
    if top.classification != ExecutionClassification.OK:
        return {
            "available": True,
            "is_repo": False,
            "reason": "not a git repository",
        }

    repo_root_raw = top.stdout.strip()
    repo_root = Path(repo_root_raw)
    if not repo_root.is_absolute() or not repo_root.exists():
        return {
            "available": True,
            "is_repo": False,
            "reason": "invalid git repository root reported",
        }

    branch_res = runner.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], timeout_seconds=2.0)
    head_res = runner.run(["git", "rev-parse", "HEAD"], timeout_seconds=2.0)
    status_res = runner.run(["git", "status", "--porcelain"], timeout_seconds=2.0)

    dirty = False
    untracked = 0
    if status_res.classification == ExecutionClassification.OK:
        lines = [ln for ln in status_res.stdout.splitlines() if ln.strip()]
        dirty = len(lines) > 0
        untracked = sum(1 for ln in lines if ln.startswith("??"))

    return {
        "available": True,
        "is_repo": True,
        "repo_root": str(repo_root),
        "branch": branch_res.stdout.strip()
        if branch_res.classification == ExecutionClassification.OK
        else None,
        "head_commit": head_res.stdout.strip()
        if head_res.classification == ExecutionClassification.OK
        else None,
        "dirty": dirty,
        "untracked_count": untracked,
    }
