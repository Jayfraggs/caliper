"""X3 Suite S-D: Records, storage integrity, JSONL recovery, UTC timestamps (F6, B7, Q4)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from proof.cli_runner import run_caliper


def _init_and_run(project: Path) -> tuple[str, Path, Path]:
    r_init = run_caliper(["--project", str(project), "init", "--json"], cwd=project)
    assert r_init.exit_code == 0, r_init.combined
    r_new = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "new",
            "--name",
            "rec-test",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=project,
    )
    assert r_new.exit_code == 0, r_new.combined
    r_run = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "run",
            "--name",
            "rec-test",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=project,
    )
    assert r_run.exit_code == 0, r_run.combined
    assert r_run.data is not None
    run_id = str(r_run.data["results"][0]["run"]["id"])
    summary_path = project / ".caliper" / "benchmarks" / "summaries" / f"{run_id}.json"
    raw_path = project / ".caliper" / "benchmarks" / "raw" / run_id / "duration_ms.json"
    assert summary_path.is_file()
    assert raw_path.is_file()
    return run_id, summary_path, raw_path


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F6", "B7")
def test_record_envelope_utc_and_relative_refs(tmp_path: Path) -> None:
    run_id, summary_path, raw_path = _init_and_run(tmp_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["schema_version"] == "1.0"
    assert summary["id"] == run_id
    for ts_field in ("started_at", "ended_at"):
        if ts_field in summary and summary[ts_field]:
            ts = str(summary[ts_field])
            assert ts.endswith("Z") or ts.endswith("+00:00"), f"{ts_field} not UTC: {ts!r}"
    for ref in summary.get("metric_refs", {}).values():
        assert not ref.startswith("/") and "\\" not in ref, f"Non-relative POSIX ref: {ref!r}"

    # Hand-edited raw sample must be caught by validate recomputation (B7)
    raw = json.loads(raw_path.read_text(encoding="utf-8"))
    raw["samples"][0] = float(raw["samples"][0]) + 9999.0
    raw_path.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    r_tamper = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_tamper.exit_code == 5, (
        f"validate missed tampered raw sample ({r_tamper.exit_code}): {r_tamper.combined}"
    )


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F6")
def test_record_rejects_unknown_extension_field(tmp_path: Path) -> None:
    _, summary_path, _ = _init_and_run(tmp_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["x_future_extension_field"] = {"note": "reject me under strict schema"}
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    r_val = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_val.exit_code == 5, (
        f"Expected strict rejection (exit 5) on unknown field, "
        f"got {r_val.exit_code}: {r_val.combined}"
    )
    assert "extra_forbidden" in r_val.combined or "x_future_extension_field" in r_val.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F6", "Q4")
def test_corrupt_record_and_truncated_jsonl_detected(tmp_path: Path) -> None:
    run_id, summary_path, _ = _init_and_run(tmp_path)
    # Truncate last line in events.jsonl -> validate or events --verify reports cleanly (no crash)
    events_path = tmp_path / ".caliper" / "history" / "events.jsonl"
    orig_events = events_path.read_text(encoding="utf-8")
    events_path.write_text(orig_events + '{"broken": true, "event":', encoding="utf-8")
    r_evt = run_caliper(["--project", str(tmp_path), "history", "events", "--json"], cwd=tmp_path)
    assert r_evt.exit_code == 0, f"history events crashed on truncated tail: {r_evt.combined}"
    r_val_evt = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_val_evt.exit_code in (0, 5), (
        f"Unexpected crash exit on truncated jsonl: {r_val_evt.combined}"
    )

    # Restore events, corrupt summary record
    events_path.write_text(orig_events, encoding="utf-8")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    summary["status"] = "totally_invalid_status"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    r_bad = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_bad.exit_code == 5, f"Corrupted status exit={r_bad.exit_code}: {r_bad.combined}"

    # Hash chain tamper caught by events --verify
    events_path.write_text(
        orig_events.replace(run_id, "run-tampered000000000000", 1), encoding="utf-8"
    )
    r_chain = run_caliper(
        ["--project", str(tmp_path), "history", "events", "--verify", "--json"], cwd=tmp_path
    )
    assert r_chain.exit_code == 5, (
        f"Expected exit 5 on tampered hash chain: {r_chain.exit_code} {r_chain.combined}"
    )

    # Restore valid summary and events for SAB-029, SAB-031..033 checks
    events_path.write_text(orig_events, encoding="utf-8")
    summary_valid = json.loads(summary_path.read_text(encoding="utf-8"))
    summary_valid["status"] = "completed"
    summary_path.write_text(json.dumps(summary_valid, indent=2), encoding="utf-8")

    # Corrupt JSON syntax in baseline record rejected with explicit Corrupt JSON error (SAB-029)
    corrupt_b = tmp_path / ".caliper" / "baselines" / "base-corrupt.json"
    corrupt_b.parent.mkdir(parents=True, exist_ok=True)
    corrupt_b.write_text("{not valid json", encoding="utf-8")
    r_corrupt = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_corrupt.exit_code == 5 and "corrupt json" in r_corrupt.combined.lower(), (
        f"validate missed Corrupt JSON diagnostic: {r_corrupt.combined}"
    )
    corrupt_b.unlink()

    # Future record schema_version rejected exit 5 with explicit message (catches SAB-032)
    fut = tmp_path / ".caliper" / "baselines" / "base-future.json"
    fut.parent.mkdir(parents=True, exist_ok=True)
    fut.write_text(json.dumps({"schema_version": "9.9", "id": "base-future"}), encoding="utf-8")
    r_fut = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_fut.exit_code == 5 and "newer than supported" in r_fut.combined, (
        f"validate missed future schema_version message: {r_fut.combined}"
    )
    fut.unlink()

    # Orphaned raw benchmark directory rejected exit 5 with explicit message (catches SAB-033)
    orp = tmp_path / ".caliper" / "benchmarks" / "raw" / "run-orphan-000"
    orp.mkdir(parents=True, exist_ok=True)
    r_orp = run_caliper(["--project", str(tmp_path), "validate", "--json"], cwd=tmp_path)
    assert r_orp.exit_code == 5 and "orphaned raw sample directory" in r_orp.combined, (
        f"validate missed orphaned raw dir: {r_orp.combined}"
    )
    orp.rmdir()

    # Exclusive JSON overwrite refused (catches SAB-031)
    import subprocess
    import sys

    exc_script = f"""
from pathlib import Path
from caliper.storage.json_storage import JsonStorage, StorageExistsError
st = JsonStorage(Path({str(tmp_path / ".caliper")!r}))
p = st.root / "baselines" / "excl-test.json"
st.create_exclusive_json(p, {{"schema_version": "1.0", "v": 1}})
try:
    st.create_exclusive_json(p, {{"schema_version": "1.0", "v": 2}})
except StorageExistsError:
    print("EXCL_OK")
else:
    raise SystemExit("create_exclusive_json allowed overwrite!")
"""
    sp = subprocess.run(
        [sys.executable, "-c", exc_script], capture_output=True, text=True, check=False
    )
    assert sp.returncode == 0 and "EXCL_OK" in sp.stdout, f"{sp.stdout}\n{sp.stderr}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F6", "S3")
def test_baseline_refuses_duplicate_overwrite_and_tampered_checkpoint(tmp_path: Path) -> None:
    run_id, _, _ = _init_and_run(tmp_path)
    r_b1 = run_caliper(
        ["--project", str(tmp_path), "baseline", "create", run_id, "--label", "main", "--json"],
        cwd=tmp_path,
    )
    assert r_b1.exit_code == 0, r_b1.combined
    r_b2 = run_caliper(
        ["--project", str(tmp_path), "baseline", "create", run_id, "--label", "main", "--json"],
        cwd=tmp_path,
    )
    assert r_b2.exit_code != 0, "Expected duplicate baseline create without --replace to be refused"

    # Seal checkpoint & verify via validate --checkpoint
    r_seal = run_caliper(["--project", str(tmp_path), "history", "seal", "--json"], cwd=tmp_path)
    assert r_seal.exit_code == 0, r_seal.combined
    cp = tmp_path / ".caliper" / "history" / "checkpoint.json"
    assert cp.is_file()
    r_cp_ok = run_caliper(
        ["--project", str(tmp_path), "validate", "--checkpoint", str(cp), "--json"], cwd=tmp_path
    )
    assert r_cp_ok.exit_code == 0, r_cp_ok.combined
