"""X5 C-3: Concurrency (baseline race, parallel runs, reader/writer) (F6, B12, S3)."""

from __future__ import annotations

import concurrent.futures
import json
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_no_traceback, check_validate_clean_or_documented
from proof.cli_runner import run_caliper


def _init_with_run(project: Path) -> str:
    assert run_caliper(["--project", str(project), "init", "--json"], cwd=project).exit_code == 0
    assert (
        run_caliper(
            [
                "--project",
                str(project),
                "benchmark",
                "new",
                "--name",
                "conc",
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                "import time; time.sleep(0.15)",
                "--json",
            ],
            cwd=project,
        ).exit_code
        == 0
    )
    r = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "run",
            "--name",
            "conc",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=project,
    )
    assert r.exit_code == 0 and r.data is not None, r.combined
    return str(r.data["results"][0]["run"]["id"])


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "B12", "S3")
def test_c3_concurrent_baseline_create_and_jsonl_integrity(tmp_path: Path) -> None:
    run_id = _init_with_run(tmp_path)

    def _create_baseline(idx: int) -> int:
        res = run_caliper(
            ["--project", str(tmp_path), "baseline", "create", run_id, "--label", "race", "--json"],
            cwd=tmp_path,
            timeout=30,
        )
        assert not check_no_traceback(res.combined), f"worker {idx} traceback: {res.combined}"
        return res.exit_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        codes = list(ex.map(_create_baseline, range(5)))

    assert codes.count(0) >= 1, f"No concurrent baseline create succeeded: {codes}"
    assert codes.count(0) == 1, f"Expected exactly 1 winner for baseline 'race', got codes={codes}"

    # Verify every JSONL event line parses cleanly (no interleaved lines)
    events = tmp_path / ".caliper" / "history" / "events.jsonl"
    if events.is_file():
        for _i, line in enumerate(events.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                json.loads(line)  # raises JSONDecodeError on corruption/interleave

    v_errs = check_validate_clean_or_documented(tmp_path)
    assert not v_errs, v_errs


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "B12")
def test_c3_concurrent_runs_and_readers_preserve_store(tmp_path: Path) -> None:
    _init_with_run(tmp_path)

    def _run_or_read(idx: int) -> int:
        if idx < 3:
            res = run_caliper(
                [
                    "--project",
                    str(tmp_path),
                    "benchmark",
                    "run",
                    "--name",
                    "conc",
                    "--warmup",
                    "0",
                    "--iterations",
                    "4",
                    "--json",
                ],
                cwd=tmp_path,
                timeout=45,
            )
        else:
            res = run_caliper(
                ["--project", str(tmp_path), "history", "runs", "--json"],
                cwd=tmp_path,
                timeout=30,
            )
        assert not check_no_traceback(res.combined), f"worker {idx} traceback: {res.combined}"
        return res.exit_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        codes = list(ex.map(_run_or_read, range(5)))

    # At least one runner succeeds (0 or 6 for insufficient samples); losers may exit 9
    assert any(c in (0, 6) for c in codes[:3]), f"All concurrent runners failed: {codes}"
    assert all(c == 0 for c in codes[3:]), f"Concurrent readers failed: {codes}"
    v_errs = check_validate_clean_or_documented(tmp_path)
    assert not v_errs, v_errs
