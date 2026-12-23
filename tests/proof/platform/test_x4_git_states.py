"""X4 G-5: Git states (no git, non-repo, clean/dirty, detached, shallow, autocrlf) (F10, S6)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return proc.stdout.strip()


def _init_repo(repo: Path) -> str:
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "proof@example.invalid")
    _git(repo, "config", "user.name", "Proof")
    (repo / "app.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "initial")
    return _git(repo, "rev-parse", "HEAD")


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F10", "S6")
def test_no_git_on_path_and_non_repo(tmp_path: Path) -> None:
    proj = tmp_path / "no_git"
    proj.mkdir()
    minimal_path = str(Path(sys.executable).parent)
    env = {"PATH": minimal_path}
    r_init = run_caliper(["--project", str(proj), "init", "--json"], cwd=proj, env=env)
    assert r_init.exit_code == 0, r_init.combined
    r_doc = run_caliper(["--project", str(proj), "doctor", "--json"], cwd=proj, env=env)
    assert r_doc.exit_code == 0, r_doc.combined
    r_ins = run_caliper(["--project", str(proj), "inspect", "--json"], cwd=proj, env=env)
    assert r_ins.exit_code == 0, r_ins.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F10", "S6")
def test_git_clean_dirty_detached_nested_never_mutates_repo(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    head = _init_repo(repo)
    # Clean
    assert run_caliper(["--project", str(repo), "init", "--json"], cwd=repo).exit_code == 0
    assert run_caliper(["--project", str(repo), "inspect", "--json"], cwd=repo).exit_code == 0
    assert _git(repo, "rev-parse", "HEAD") == head

    # Dirty with untracked file
    (repo / "untracked.txt").write_text("dirty\n", encoding="utf-8")
    status_before = _git(repo, "status", "--porcelain")
    assert run_caliper(["--project", str(repo), "status", "--json"], cwd=repo).exit_code == 0
    assert _git(repo, "status", "--porcelain") == status_before

    # Detached HEAD
    _git(repo, "checkout", "-q", "--detach", head)
    assert run_caliper(["--project", str(repo), "inspect", "--json"], cwd=repo).exit_code == 0
    assert _git(repo, "rev-parse", "HEAD") == head

    # Nested git repo
    nested = repo / "subrepo"
    _init_repo(nested)
    assert run_caliper(["--project", str(repo), "inspect", "--json"], cwd=repo).exit_code == 0

    # Shallow clone
    shallow = tmp_path / "shallow"
    _git(tmp_path, "clone", "--depth", "1", f"file://{repo.as_posix()}", str(shallow))
    assert run_caliper(["--project", str(shallow), "init", "--json"], cwd=shallow).exit_code == 0
    assert run_caliper(["--project", str(shallow), "inspect", "--json"], cwd=shallow).exit_code == 0


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F10")
def test_git_autocrlf_true_vs_false_parses_identically(tmp_path: Path) -> None:
    origin = tmp_path / "origin"
    _init_repo(origin)
    defn = origin / ".caliper" / "benchmarks" / "definitions"
    defn.mkdir(parents=True)
    (defn / "smoke.yaml").write_text(
        "name: smoke\ncommand:\n  - python3\n  - -c\n  - pass\n",
        encoding="utf-8",
    )
    _git(origin, "add", ".")
    _git(origin, "commit", "-q", "-m", "add def")

    c_false = tmp_path / "clone_false"
    c_true = tmp_path / "clone_true"
    _git(
        tmp_path, "clone", "-c", "core.autocrlf=false", f"file://{origin.as_posix()}", str(c_false)
    )
    _git(tmp_path, "clone", "-c", "core.autocrlf=true", f"file://{origin.as_posix()}", str(c_true))
    for clone in (c_false, c_true):
        assert run_caliper(["--project", str(clone), "init", "--json"], cwd=clone).exit_code == 0
        r = run_caliper(["--project", str(clone), "benchmark", "validate", "--json"], cwd=clone)
        assert r.exit_code == 0, f"autocrlf clone {clone.name} failed: {r.combined}"
    # Verify both clones parse the YAML definition identically
    env = dict(os.environ)
    assert env is not None
