"""Interleaved A/B scheduling, paired bootstrap statistics, and detached Git worktrees (T4)."""

from __future__ import annotations

import random
import shutil
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from caliper.benchmarking.models import MetricDirection
from caliper.benchmarking.statistics import percentile_r7
from caliper.execution import CommandRunner, ExecutionClassification

Side = Literal["A", "B"]


def build_interleaved_schedule(
    rounds: int,
    *,
    seed: int = 42,
) -> list[tuple[int, Side, Side]]:
    """Return a reproducible per-round `(round_idx, first, second)` alternating schedule."""
    if rounds < 1:
        raise ValueError(f"rounds must be >= 1, got {rounds}.")
    rng = random.Random(seed)
    schedule: list[tuple[int, Side, Side]] = []
    for idx in range(rounds):
        if rng.random() < 0.5:
            schedule.append((idx, "A", "B"))
        else:
            schedule.append((idx, "B", "A"))
    return schedule


def paired_bootstrap_ab(
    baseline_rounds: Sequence[float],
    candidate_rounds: Sequence[float],
    *,
    direction: MetricDirection = MetricDirection.LOWER_IS_BETTER,
    confidence_level: float = 0.95,
    iterations: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Compute a seeded paired bootstrap CI on per-round worsening percentage.

    Assumes rounds are roughly exchangeable; slow drift between rounds cancels out
    within each pair, while shared caches / CPU frequency effects are not eliminated.
    """
    if len(baseline_rounds) != len(candidate_rounds):
        raise ValueError("baseline_rounds and candidate_rounds must have the same length.")
    if not baseline_rounds:
        raise ValueError("At least one A/B round pair is required.")

    round_diffs_pct: list[float] = []
    for base_val, cand_val in zip(baseline_rounds, candidate_rounds, strict=True):
        if base_val <= 0.0:
            raise ValueError(f"Baseline round value must be > 0, got {base_val}.")
        if direction == MetricDirection.LOWER_IS_BETTER:
            pct = ((cand_val - base_val) / base_val) * 100.0
        else:
            pct = ((base_val - cand_val) / base_val) * 100.0
        round_diffs_pct.append(pct)

    n = len(round_diffs_pct)
    point_pct = percentile_r7(sorted(round_diffs_pct), 0.5)
    rng = random.Random(seed)
    boot_medians: list[float] = []
    for _ in range(iterations):
        draw = sorted(rng.choices(round_diffs_pct, k=n))
        boot_medians.append(percentile_r7(draw, 0.5))
    boot_medians.sort()
    alpha = 1.0 - confidence_level
    lower_pct = percentile_r7(boot_medians, alpha / 2.0)
    upper_pct = percentile_r7(boot_medians, 1.0 - alpha / 2.0)

    return {
        "method": "paired_bootstrap_ab",
        "rounds": n,
        "point_pct": round(point_pct, 4),
        "lower_pct": round(lower_pct, 4),
        "upper_pct": round(upper_pct, 4),
        "confidence_level": confidence_level,
        "iterations": iterations,
        "seed": seed,
        "assumptions": (
            "Rounds are treated as exchangeable pairs; interleaving reduces slow drift "
            "but does not eliminate shared caches, build artifacts, or CPU frequency scaling."
        ),
    }


def _worktrees_root(repo_root: Path) -> Path:
    return repo_root / ".caliper" / "cache" / "worktrees"


def _remove_if_empty(directory: Path) -> None:
    try:
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    except OSError:
        pass


def cleanup_stale_ab_worktrees(repo_root: Path) -> int:
    """Remove stale directories strictly inside `.caliper/cache/worktrees/` and prune Git."""
    root = _worktrees_root(repo_root)
    removed = 0
    if root.is_dir():
        for child in list(root.iterdir()):
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
                removed += 1
    CommandRunner(repo_root).run(["git", "worktree", "prune"])
    return removed


@contextmanager
def detached_ab_worktree(
    repo_root: Path,
    ref: str,
    *,
    ab_id: str,
    side: Side,
) -> Generator[Path, None, None]:
    """Check out `ref` in a detached worktree under `.caliper/cache/worktrees/`."""
    wt_dir = _worktrees_root(repo_root) / ab_id / side
    wt_dir.parent.mkdir(parents=True, exist_ok=True)
    runner = CommandRunner(repo_root)
    res = runner.run(["git", "worktree", "add", "--detach", str(wt_dir), ref])
    if res.classification != ExecutionClassification.OK:
        _remove_if_empty(wt_dir.parent)
        raise RuntimeError(f"git worktree add failed for ref {ref!r}: {res.stderr.strip()}")
    try:
        yield wt_dir
    finally:
        runner.run(["git", "worktree", "remove", "--force", str(wt_dir)])
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)
        _remove_if_empty(wt_dir.parent)
        runner.run(["git", "worktree", "prune"])


@contextmanager
def snapshot_worktree(
    repo_root: Path,
    *,
    ab_id: str,
    side: Side = "B",
    max_total_bytes: int = 256 * 1024 * 1024,
) -> Generator[Path, None, None]:
    """Snapshot current working tree regular files via `git ls-files -co --exclude-standard`."""
    snap_dir = _worktrees_root(repo_root) / ab_id / f"{side}_worktree"
    snap_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = repo_root.resolve()
    try:
        ls = CommandRunner(repo_root).run(["git", "ls-files", "-co", "--exclude-standard"])
        if ls.classification != ExecutionClassification.OK:
            raise RuntimeError(f"git ls-files failed: {ls.stderr.strip()}")
        copied_bytes = 0
        for rel in ls.stdout.splitlines():
            if not rel.strip():
                continue
            norm = rel.replace("\\", "/").removeprefix("./")
            if (
                norm == ".caliper"
                or norm.startswith(".caliper/")
                or norm == ".git"
                or norm.startswith(".git/")
            ):
                continue
            src = repo_root / rel
            if src.is_symlink() or not src.is_file():
                continue
            try:
                src.resolve().relative_to(root_resolved)
            except ValueError:
                continue
            size = src.stat().st_size
            if copied_bytes + size > max_total_bytes:
                raise RuntimeError(
                    f"WORKTREE snapshot exceeded max_total_bytes ({max_total_bytes})."
                )
            dst = snap_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied_bytes += size
        yield snap_dir
    finally:
        if snap_dir.exists():
            shutil.rmtree(snap_dir, ignore_errors=True)
        _remove_if_empty(snap_dir.parent)
