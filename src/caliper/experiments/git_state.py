"""Read-only Git state inspection and non-Git hash fallback (never mutates Git)."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from pathlib import Path

from caliper.execution import CommandRunner, ExecutionClassification, find_executable
from caliper.experiments.models import GitState


def _hash_files(project_root: Path, files: Sequence[str]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in files:
        p = project_root / rel
        if p.is_file():
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def capture_git_start_state(
    project_root: Path,
    *,
    runner: CommandRunner | None = None,
    git_executable: str | None = None,
) -> GitState:
    """Capture starting Git commit, branch, and dirty state without mutating Git."""
    cmd_runner = runner or CommandRunner(project_root)
    git_bin = git_executable if git_executable is not None else str(find_executable("git") or "")
    if not git_bin:
        return GitState(git_available=False, revert_safety="unknown")

    inside = cmd_runner.run([git_bin, "rev-parse", "--is-inside-work-tree"], cwd=project_root)
    if inside.classification != ExecutionClassification.OK or inside.stdout.strip() != "true":
        return GitState(git_available=False, revert_safety="unknown")

    branch_res = cmd_runner.run([git_bin, "rev-parse", "--abbrev-ref", "HEAD"], cwd=project_root)
    commit_res = cmd_runner.run([git_bin, "rev-parse", "HEAD"], cwd=project_root)
    status_res = cmd_runner.run([git_bin, "status", "--porcelain"], cwd=project_root)

    branch = (
        branch_res.stdout.strip()
        if branch_res.classification == ExecutionClassification.OK
        else None
    )
    start_commit = (
        commit_res.stdout.strip()
        if commit_res.classification == ExecutionClassification.OK
        else None
    )
    dirty = (
        bool(status_res.stdout.strip())
        if status_res.classification == ExecutionClassification.OK
        else False
    )

    return GitState(
        git_available=True,
        branch=branch,
        start_commit=start_commit,
        dirty_at_start=dirty,
        dirty_acknowledged=not dirty,
        revert_safety="dirty_at_start" if dirty else "safe",
    )


def capture_git_change_state(
    project_root: Path,
    start_state: GitState,
    *,
    changed_files: Sequence[str] = (),
    runner: CommandRunner | None = None,
    git_executable: str | None = None,
) -> tuple[GitState, str]:
    """Capture changed files, diff hash, file hashes, and revert command text (never mutates Git).

    Returns (updated_git_state, diff_text).
    """
    cmd_runner = runner or CommandRunner(project_root)
    git_bin = git_executable if git_executable is not None else str(find_executable("git") or "")

    if not start_state.git_available or not git_bin:
        file_list = list(changed_files)
        return (
            GitState(
                git_available=False,
                changed_files=file_list,
                file_hashes=_hash_files(project_root, file_list),
                revert_safety="unknown",
                revert_command_text=None,
            ),
            "",
        )

    base_ref = start_state.start_commit or "HEAD"
    names_res = cmd_runner.run([git_bin, "diff", "--name-only", base_ref], cwd=project_root)
    diff_res = cmd_runner.run([git_bin, "diff", base_ref], cwd=project_root)
    head_res = cmd_runner.run([git_bin, "rev-parse", "HEAD"], cwd=project_root)

    detected_files = (
        [line.strip() for line in names_res.stdout.splitlines() if line.strip()]
        if names_res.classification == ExecutionClassification.OK
        else []
    )
    merged_files = sorted(set(changed_files) | set(detected_files))
    diff_text = diff_res.stdout if diff_res.classification == ExecutionClassification.OK else ""
    diff_hash = hashlib.sha256(diff_text.encode("utf-8")).hexdigest() if diff_text else None
    head_commit = (
        head_res.stdout.strip() if head_res.classification == ExecutionClassification.OK else None
    )
    candidate_commit = head_commit if head_commit != start_state.start_commit else None

    revert_cmd: str | None = None
    if start_state.start_commit and merged_files:
        quoted = " ".join(merged_files)
        revert_cmd = f"git restore --source={start_state.start_commit} -- {quoted}"

    return (
        GitState(
            git_available=True,
            branch=start_state.branch,
            start_commit=start_state.start_commit,
            dirty_at_start=start_state.dirty_at_start,
            dirty_acknowledged=start_state.dirty_acknowledged,
            changed_files=merged_files,
            candidate_commit=candidate_commit,
            diff_hash=diff_hash,
            file_hashes=_hash_files(project_root, merged_files),
            revert_safety="dirty_at_start" if start_state.dirty_at_start else "safe",
            revert_command_text=revert_cmd,
        ),
        diff_text,
    )
