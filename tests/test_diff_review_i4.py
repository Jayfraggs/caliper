"""Tests for I4: read-only `caliper review` joining Git diffs with stored evidence and risk."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from typer.testing import CliRunner

from caliper.cli import app
from caliper.cli.review import REVIEW_SCHEMA, parse_name_status

runner = CliRunner()


def test_parse_name_status_handles_renames() -> None:
    raw = "M\tsrc/app.py\nR100\tsrc/old.py\tsrc/new.py\n"
    parsed = parse_name_status(raw)
    assert parsed == [
        {"status": "M", "path": "src/app.py"},
        {"status": "R", "old_path": "src/old.py", "path": "src/new.py"},
    ]


def test_review_non_git_exits_8(tmp_path: Path) -> None:
    res = runner.invoke(app, ["--project", str(tmp_path), "review"])
    assert res.exit_code == 8


def test_review_joins_profiles_benchmarks_risk_and_absence(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)
    subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "T"], cwd=repo, check=True)

    (repo / "src").mkdir()
    (repo / "src" / "hot.py").write_text("def parse(x): return x\n", encoding="utf-8")
    (repo / "src" / "untracked_doc.md").write_text("hi\n", encoding="utf-8")
    (repo / "package.json").write_text('{"name":"demo"}\n', encoding="utf-8")
    (repo / "test_demo.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, stdout=subprocess.DEVNULL)

    # Seed stored profile hotspot and benchmark definition referencing src/hot.py
    cal = repo / ".caliper"
    (cal / "profiles").mkdir(parents=True)
    (cal / "profiles" / "prof-1.json").write_text(
        json.dumps(
            {
                "id": "prof-1",
                "top_functions": [{"name": "parse", "location": "src/hot.py:1"}],
            }
        ),
        encoding="utf-8",
    )
    (cal / "benchmarks" / "definitions").mkdir(parents=True)
    (cal / "benchmarks" / "definitions" / "bench-hot.yaml").write_text(
        "name: bench-hot\ncommand: ['python3', 'src/hot.py']\n",
        encoding="utf-8",
    )

    # Modify hot.py (evidence), package.json (AMBER), delete test_ok (RED), edit unreferenced doc
    (repo / "src" / "hot.py").write_text("def parse(x): return x + 1\n", encoding="utf-8")
    (repo / "package.json").write_text('{"name":"demo","version":"2.0"}\n', encoding="utf-8")
    (repo / "test_demo.py").write_text("# test removed\n", encoding="utf-8")
    (repo / "src" / "untracked_doc.md").write_text("updated\n", encoding="utf-8")

    res = runner.invoke(app, ["--project", str(repo), "review", "--json"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["schema"] == REVIEW_SCHEMA
    assert data["read_only"] is True
    assert data["risk_tier"] == "RED"
    assert "src/untracked_doc.md" in data["no_evidence_files"]
    kinds = {i["kind"] for i in data["items"]}
    assert {"profile_hotspot", "benchmark_reference", "risk_signal"}.issubset(kinds)
    blob = res.stdout.lower()
    assert "faster" not in blob and "slower" not in blob and "performance-neutral" not in blob

    # --fail-on-risk red exits 7
    gated = runner.invoke(app, ["--project", str(repo), "review", "--fail-on-risk", "red"])
    assert gated.exit_code == 7
