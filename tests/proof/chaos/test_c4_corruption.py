"""X5 C-4: Systematic byte-level corruption of stored files (F6, Q4)."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import pytest

from proof.chaos_invariants import check_exit_code_documented, check_no_traceback
from proof.cli_runner import run_caliper


def _make_clean_store(root: Path) -> tuple[str, Path, Path]:
    assert run_caliper(["--project", str(root), "init", "--json"], cwd=root).exit_code == 0
    assert (
        run_caliper(
            [
                "--project",
                str(root),
                "benchmark",
                "new",
                "--name",
                "corr",
                "--command",
                sys.executable,
                "--command",
                "-c",
                "--command",
                "pass",
                "--json",
            ],
            cwd=root,
        ).exit_code
        == 0
    )
    r = run_caliper(
        [
            "--project",
            str(root),
            "benchmark",
            "run",
            "--name",
            "corr",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=root,
    )
    assert r.exit_code == 0 and r.data is not None, r.combined
    run_id = str(r.data["results"][0]["run"]["id"])
    summary = root / ".caliper" / "benchmarks" / "summaries" / f"{run_id}.json"
    raw = root / ".caliper" / "benchmarks" / "raw" / run_id / "duration_ms.json"
    return run_id, summary, raw


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.chaos
@pytest.mark.requirement("F6", "Q4")
@pytest.mark.parametrize(
    "mode",
    [
        "zero_summary",
        "nul_summary",
        "bad_utf8_summary",
        "truncate_summary",
        "missing_raw",
        "missing_summary",
        "bad_utf8_config",
        "zero_events",
        "bad_utf8_events",
    ],
)
def test_c4_validate_reports_corruption_without_traceback(tmp_path: Path, mode: str) -> None:
    clean = tmp_path / "clean"
    clean.mkdir()
    _, summary_rel_src, raw_rel_src = _make_clean_store(clean)
    target = tmp_path / f"case-{mode}"
    shutil.copytree(clean, target)

    summary = target / summary_rel_src.relative_to(clean)
    raw = target / raw_rel_src.relative_to(clean)
    cfg = target / ".caliper" / "config.yaml"
    events = target / ".caliper" / "history" / "events.jsonl"

    if mode == "zero_summary":
        summary.write_bytes(b"")
    elif mode == "nul_summary":
        summary.write_bytes(b"\x00\x00\x00\x00")
    elif mode == "bad_utf8_summary":
        summary.write_bytes(b"\xff\xfe\xfd{broken")
    elif mode == "truncate_summary":
        raw_bytes = summary.read_bytes()
        summary.write_bytes(raw_bytes[: max(1, len(raw_bytes) // 3)])
    elif mode == "missing_raw":
        raw.unlink()
    elif mode == "missing_summary":
        summary.unlink()
    elif mode == "bad_utf8_config":
        cfg.write_bytes(b"\xff\xfe: bad")
    elif mode == "zero_events":
        events.write_bytes(b"")
    elif mode == "bad_utf8_events":
        events.write_bytes(b"\xff\xfe\n")

    rv = run_caliper(["--project", str(target), "validate", "--json"], cwd=target, timeout=30)
    assert not check_exit_code_documented(rv.exit_code), f"{mode}: exit={rv.exit_code}"
    assert not check_no_traceback(rv.combined), f"{mode}: traceback in validate:\n{rv.combined}"
    if mode != "zero_events":
        assert rv.exit_code in (2, 5), (
            f"{mode}: expected exit 2 or 5, got {rv.exit_code}: {rv.combined}"
        )
    if mode == "bad_utf8_summary":
        assert "invalid utf-8" in rv.combined.lower(), (
            f"bad_utf8_summary missed Invalid UTF-8 diagnostic: {rv.combined}"
        )
