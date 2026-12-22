"""Tests for T4: interleaved A/B schedule, paired bootstrap drift resilience, and Git worktrees."""

from __future__ import annotations

import random
import subprocess
from pathlib import Path

import pytest

from caliper.benchmarking.ab import (
    build_interleaved_schedule,
    cleanup_stale_ab_worktrees,
    detached_ab_worktree,
    paired_bootstrap_ab,
)
from caliper.benchmarking.models import MetricDirection
from caliper.regression.engine import bootstrap_worsening_interval


def test_interleaved_schedule_is_reproducible() -> None:
    s1 = build_interleaved_schedule(12, seed=123)
    s2 = build_interleaved_schedule(12, seed=123)
    assert s1 == s2
    assert len(s1) == 12
    assert {first for _, first, _ in s1} == {"A", "B"}
    assert all({a, b} == {"A", "B"} for _, a, b in s1)


def test_paired_bootstrap_cancels_linear_drift_and_detects_slowdown() -> None:
    # Zero true change + strong linear time drift (+2% per time slot)
    rng = random.Random(42)
    base_rounds: list[float] = []
    cand_rounds: list[float] = []
    for r in range(20):
        drift = 1.0 + 0.02 * r
        base_rounds.append(100.0 * drift + rng.gauss(0.0, 0.3))
        cand_rounds.append(100.0 * drift + rng.gauss(0.0, 0.3))

    paired = paired_bootstrap_ab(base_rounds, cand_rounds, iterations=500, seed=42)
    assert paired["method"] == "paired_bootstrap_ab"
    assert paired["lower_pct"] <= 0.0 <= paired["upper_pct"]
    assert abs(paired["point_pct"]) < 1.0

    # Sequential (unpaired) comparison sees huge spurious drift if A ran before B.
    seq_base = [100.0 * (1.0 + 0.02 * r) for r in range(20)]
    seq_cand = [100.0 * (1.0 + 0.02 * (r + 20)) for r in range(20)]
    unpaired = bootstrap_worsening_interval(
        seq_base, seq_cand, MetricDirection.LOWER_IS_BETTER, iterations=500, seed=42
    )
    assert unpaired.lower_pct > 10.0

    # Injected 10% slowdown is cleanly detected.
    slow_cand = [v * 1.10 for v in base_rounds]
    det = paired_bootstrap_ab(base_rounds, slow_cand, iterations=500, seed=42)
    assert det["lower_pct"] > 5.0


def test_detached_ab_worktree_preserves_user_tree_and_cleans_up(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)

    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "v1"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
    sha1 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

    (repo / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
    subprocess.run(["git", "commit", "-am", "v2"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
    sha2 = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

    # Leave an uncommitted edit in the user's tree and verify it is untouched.
    (repo / "uncommitted.txt").write_text("keep me\n", encoding="utf-8")
    status_before = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True)

    with (
        detached_ab_worktree(repo, sha1, ab_id="ab-demo", side="A") as wt_a,
        detached_ab_worktree(repo, sha2, ab_id="ab-demo", side="B") as wt_b,
    ):
        assert "VALUE = 1" in (wt_a / "app.py").read_text(encoding="utf-8")
        assert "VALUE = 2" in (wt_b / "app.py").read_text(encoding="utf-8")

    assert not wt_a.exists()
    assert not wt_b.exists()
    status_after = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo, text=True)
    assert status_after == status_before

    # Cleanup also runs when an exception interrupts the session.
    with (
        pytest.raises(RuntimeError, match="boom"),
        detached_ab_worktree(repo, sha1, ab_id="ab-crash", side="A") as wt_c,
    ):
        assert wt_c.exists()
        raise RuntimeError("boom")
    assert not wt_c.exists()

    # Stale worktree sweep removes orphaned directories inside .caliper/cache/worktrees/.
    stale = repo / ".caliper" / "cache" / "worktrees" / "ab-stale"
    stale.mkdir(parents=True)
    assert cleanup_stale_ab_worktrees(repo) >= 1
    assert not stale.exists()


def test_cli_benchmark_ab_worktree_and_no_git(tmp_path: Path) -> None:
    import json
    import sys

    from typer.testing import CliRunner

    from caliper.cli import app

    cli = CliRunner()
    # Non-Git directory exits 8
    no_git = cli.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "ab",
            "--name",
            "ab-demo",
            "--baseline-ref",
            "HEAD",
        ],
    )
    assert no_git.exit_code == 8

    repo = tmp_path / "ab-repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)
    (repo / "work.py").write_text("print('base')\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)

    cal = repo / ".caliper"
    (cal / "benchmarks" / "definitions").mkdir(parents=True)
    (cal / "config.yaml").write_text('schema_version: "1.7"\n', encoding="utf-8")
    py_exe = sys.executable.replace("\\", "/")
    (cal / "benchmarks" / "definitions" / "ab-demo.yaml").write_text(
        f'schema_version: "1.0"\nname: ab-demo\ncommand: ["{py_exe}", "work.py"]\n',
        encoding="utf-8",
    )
    # Uncommitted change tested via WORKTREE snapshot
    (repo / "work.py").write_text("print('cand')\n", encoding="utf-8")

    res = cli.invoke(
        app,
        [
            "--project",
            str(repo),
            "benchmark",
            "ab",
            "--name",
            "ab-demo",
            "--baseline-ref",
            "HEAD",
            "--candidate-ref",
            "WORKTREE",
            "--rounds",
            "3",
            "--seed",
            "7",
            "--json",
        ],
    )
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    ab_rec = data["ab"]
    assert ab_rec["rounds"] == 3
    assert len(ab_rec["baseline_samples_ms"]) == 3
    assert len(ab_rec["candidate_samples_ms"]) == 3
    assert (cal / "ab" / f"{ab_rec['id']}.json").is_file()
    assert not (cal / "cache" / "worktrees" / ab_rec["id"]).exists()

    from caliper.benchmarking.ab import snapshot_worktree

    with snapshot_worktree(repo, ab_id="ab-excl-check") as snap:
        assert (snap / "work.py").is_file()
        assert not (snap / ".caliper").exists()
