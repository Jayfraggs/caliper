"""Interleaved A/B scheduling, paired bootstrap statistics, and detached Git worktrees (T4)."""

from __future__ import annotations

import random
import shutil
import subprocess
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Literal

from caliper.benchmarking.models import MetricDirection
from caliper.benchmarking.statistics import percentile_r7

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


def cleanup_stale_ab_worktrees(repo_root: Path) -> int:
    """Remove stale directories strictly inside `.caliper/cache/worktrees/` and prune Git."""
    root = _worktrees_root(repo_root)
    removed = 0
    if root.is_dir():
        for child in list(root.iterdir()):
            if child.is_dir():
                shutil.rmtree(child, ignore_errors=True)
                removed += 1
    subprocess.run(
        ["git", "worktree", "prune"],
        cwd=repo_root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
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
    subprocess.run(
        ["git", "worktree", "add", "--detach", str(wt_dir), ref],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        yield wt_dir
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(wt_dir)],
            cwd=repo_root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)
        subprocess.run(
            ["git", "worktree", "prune"],
            cwd=repo_root,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
