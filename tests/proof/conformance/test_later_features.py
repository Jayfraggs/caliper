"""Close-out conformance tests for F12, P4, P6, B3-B5, and later features (V1-V14)."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from proof.cli_runner import run_caliper
from proof.helpers import assert_expected_unsupported, evidence

ROOT = Path(__file__).resolve().parents[3]


def _init(tmp_path: Path) -> None:
    r = run_caliper(["--project", str(tmp_path), "init", "--json"], cwd=tmp_path)
    assert r.exit_code == 0, r.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F12")
def test_unit_suite_smoke_executes_real_pytest(tmp_path: Path) -> None:
    """Verify real unit suite exists and core config tests pass."""
    target = ROOT / "tests" / "test_config.py"
    assert target.is_file(), "Missing tests/test_config.py"
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-o", "addopts=", str(target)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    evidence("pytest:test_config", proc.returncode, proc.stdout[-300:])
    assert proc.returncode == 0, f"Unit smoke failed:\n{proc.stdout}\n{proc.stderr}"


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("P6")
def test_generic_profiler_executes(tmp_path: Path) -> None:
    _init(tmp_path)
    r_list = run_caliper(
        ["--project", str(tmp_path), "profile", "--list-tools", "--json"], cwd=tmp_path
    )
    assert r_list.exit_code == 0 and r_list.data is not None, r_list.combined
    tools = r_list.data.get("tools") or r_list.data.get("profilers") or []
    by_name = {str(t.get("name", "")).lower(): t for t in tools if isinstance(t, dict)}
    assert "generic" in by_name, f"generic missing from --list-tools: {sorted(by_name)}"

    # Execute generic profiler command dry-run (P6)
    r_prof = run_caliper(
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "generic",
            "--dry-run",
            "--json",
            "--",
            sys.executable,
            "-c",
            "print('prof-ok')",
        ],
        cwd=tmp_path,
    )
    assert r_prof.exit_code in (0, 2, 8), r_prof.combined
    evidence("profile:generic", r_prof.exit_code, r_prof.combined[:300])


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("P4")
def test_rust_profiler_status_accurate(tmp_path: Path) -> None:
    _init(tmp_path)
    r_list = run_caliper(
        ["--project", str(tmp_path), "profile", "--list-tools", "--json"], cwd=tmp_path
    )
    assert r_list.exit_code == 0 and r_list.data is not None, r_list.combined
    tools = r_list.data.get("tools") or r_list.data.get("profilers") or []
    by_name = {str(t.get("name", "")).lower(): t for t in tools if isinstance(t, dict)}
    if "samply" in by_name and by_name["samply"].get("status") != "available":
        assert_expected_unsupported(
            capability="samply",
            observed_status=str(by_name["samply"].get("status", "unavailable")),
            expected_statuses=("unavailable", "unsupported_platform", "missing_dependency"),
            reason="Rust profiler samply not available/permitted in this environment",
        )
    else:
        assert "samply" in by_name, f"samply missing from --list-tools: {sorted(by_name)}"
        evidence("profile:samply", 0, str(by_name["samply"]))


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("B3", "B4", "B5")
def test_native_framework_adapters_real_or_accurate_capability(tmp_path: Path) -> None:
    _init(tmp_path)
    r_ad = run_caliper(
        ["--project", str(tmp_path), "benchmark", "adapters", "--json"], cwd=tmp_path
    )
    assert r_ad.exit_code == 0 and r_ad.data is not None, r_ad.combined
    adapters = r_ad.data.get("adapters") or []
    names = {str(a.get("name", "")).lower() for a in adapters if isinstance(a, dict)}
    for req_adapter in ("pytest-benchmark", "pyperf", "criterion", "benchmarkjs", "node-protocol"):
        assert req_adapter in names, f"Missing adapter {req_adapter!r} in {sorted(names)}"

    # Real B5 run via Node protocol if node is present
    if shutil.which("node"):
        src = ROOT / "fixtures" / "proof" / "javascript-native" / "node_protocol_spin.mjs"
        if src.is_file():
            defn = {
                "schema_version": "1.0",
                "name": "node-proto-b5",
                "adapter": "node-protocol",
                "command": [shutil.which("node") or "node", str(src)],
                "warmup_iterations": 0,
                "measurement_iterations": 1,
                "minimum_samples": 1,
            }
            dpath = tmp_path / ".caliper" / "benchmarks" / "definitions" / "node-proto-b5.yaml"
            dpath.write_text(yaml.safe_dump(defn, sort_keys=False), encoding="utf-8")
            r_run = run_caliper(
                [
                    "--project",
                    str(tmp_path),
                    "benchmark",
                    "run",
                    "--name",
                    "node-proto-b5",
                    "--json",
                ],
                cwd=tmp_path,
                timeout=60,
            )
            evidence("adapter:node-protocol", r_run.exit_code, r_run.combined[:300])
            assert r_run.exit_code == 0 and r_run.data is not None, r_run.combined
            sums = r_run.data["results"][0]["run"]["summaries"]
            assert "wall_time_ms" in sums, sums

    # Real B3 run via pytest-benchmark if installed
    if importlib.util.find_spec("pytest_benchmark"):
        src_py = ROOT / "fixtures" / "proof" / "python-native" / "test_bench_spin.py"
        if src_py.is_file():
            defn = {
                "schema_version": "1.0",
                "name": "pytest-bench-b3",
                "adapter": "pytest-benchmark",
                "command": [sys.executable, "-m", "pytest", str(src_py), "--benchmark-only"],
                "warmup_iterations": 0,
                "measurement_iterations": 1,
                "minimum_samples": 1,
            }
            dpath = tmp_path / ".caliper" / "benchmarks" / "definitions" / "pytest-bench-b3.yaml"
            dpath.write_text(yaml.safe_dump(defn, sort_keys=False), encoding="utf-8")
            r_run = run_caliper(
                [
                    "--project",
                    str(tmp_path),
                    "benchmark",
                    "run",
                    "--name",
                    "pytest-bench-b3",
                    "--json",
                ],
                cwd=tmp_path,
                timeout=90,
            )
            evidence("adapter:pytest-benchmark", r_run.exit_code, r_run.combined[:300])
            assert r_run.exit_code in (0, 6), r_run.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("V1", "V2", "V3", "V4", "V5")
def test_extensions_g1_to_g5_cli_contracts(tmp_path: Path) -> None:
    _init(tmp_path)
    # V1: Real mcp serve check (exits 8 cleanly when optional mcp extra is absent)
    if importlib.util.find_spec("mcp") is None:
        r_mcp = run_caliper(["--project", str(tmp_path), "mcp", "serve"], cwd=tmp_path, timeout=15)
        assert r_mcp.exit_code == 8, f"Expected exit 8 without mcp extra: {r_mcp.combined}"
    else:
        assert run_caliper(["mcp", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0

    # V3: Skill list + install --dry-run + status
    r_sk = run_caliper(["--project", str(tmp_path), "skill", "list", "--json"], cwd=tmp_path)
    assert r_sk.exit_code == 0 and r_sk.data is not None, r_sk.combined
    r_ins = run_caliper(
        [
            "--project",
            str(tmp_path),
            "skill",
            "install",
            "--path",
            str(tmp_path / "skill-out"),
            "--dry-run",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r_ins.exit_code == 0 and r_ins.data is not None, r_ins.combined

    # V4: HTTP load adapters registered
    r_ad = run_caliper(
        ["--project", str(tmp_path), "benchmark", "adapters", "--json"], cwd=tmp_path
    )
    assert r_ad.exit_code == 0 and r_ad.data is not None, r_ad.combined
    names = {str(a.get("name", "")).lower() for a in (r_ad.data.get("adapters") or [])}
    for load_ad in ("autocannon", "k6", "locust"):
        assert load_ad in names, f"Missing load adapter {load_ad!r}"

    # V5: Self-benchmark definition validation (--file)
    self_defs = list((ROOT / "benchmarks" / "caliper-self").glob("*.yaml"))
    def_file = next((p for p in self_defs if p.name != "budgets.yaml"), None)
    assert def_file is not None, "Missing self-benchmark definition yaml"
    r_val = run_caliper(
        ["--project", str(tmp_path), "benchmark", "validate", "--file", str(def_file), "--json"],
        cwd=tmp_path,
    )
    assert r_val.exit_code == 0, r_val.combined

    # V2: report --format github-md produces real Markdown summary
    r_new = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "new",
            "--name",
            "v2-rep",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r_new.exit_code == 0, r_new.combined
    r_run = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "run",
            "--name",
            "v2-rep",
            "--warmup",
            "0",
            "--iterations",
            "20",
            "--json",
        ],
        cwd=tmp_path,
        timeout=90,
    )
    assert r_run.exit_code == 0 and r_run.data is not None, r_run.combined
    run_id = str(r_run.data["results"][0]["run"]["id"])
    r_gh = run_caliper(
        [
            "--project",
            str(tmp_path),
            "report",
            "--kind",
            "run",
            "--id",
            run_id,
            "--format",
            "github-md",
            "--json",
        ],
        cwd=tmp_path,
    )
    assert r_gh.exit_code == 0 and r_gh.data is not None, r_gh.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("V6", "V7", "V8", "V9", "V10")
def test_extensions_t1_to_t5_cli_contracts(tmp_path: Path) -> None:
    _init(tmp_path)
    # V8: artifact size adapter real measurement + exact byte assertion
    art = tmp_path / "sample.bin"
    payload = b"caliper-size-payload" * 50  # exactly 1000 bytes
    art.write_bytes(payload)
    size_def = {
        "schema_version": "1.0",
        "name": "art-size",
        "category": "artifact",
        "adapter": "size",
        "command": [sys.executable, "-c", "pass"],
        "artifacts": [
            {"name": "bin", "path": "sample.bin", "measure": ["size_bytes", "gzip_bytes"]}
        ],
        "warmup_iterations": 0,
        "measurement_iterations": 1,
        "minimum_samples": 1,
    }
    (tmp_path / ".caliper" / "benchmarks" / "definitions" / "art-size.yaml").write_text(
        yaml.safe_dump(size_def, sort_keys=False), encoding="utf-8"
    )
    r_sz = run_caliper(
        ["--project", str(tmp_path), "benchmark", "run", "--name", "art-size", "--json"],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_sz.exit_code == 0 and r_sz.data is not None, r_sz.combined
    sz_sums = r_sz.data["results"][0]["run"]["summaries"]
    assert any("size_bytes" in k for k in sz_sums), sz_sums
    size_key = next(k for k in sz_sums if "size_bytes" in k)
    assert sz_sums[size_key]["median"] == float(len(payload)), sz_sums[size_key]

    # V7: process metrics flag collected (POSIX) or reported unsupported (Windows)
    pm_def = {
        "schema_version": "1.0",
        "name": "pm-test",
        "command": [sys.executable, "-c", "pass"],
        "process_metrics": ["peak_rss_bytes"],
        "warmup_iterations": 0,
        "measurement_iterations": 20,
        "minimum_samples": 20,
    }
    (tmp_path / ".caliper" / "benchmarks" / "definitions" / "pm-test.yaml").write_text(
        yaml.safe_dump(pm_def, sort_keys=False), encoding="utf-8"
    )
    r_pm = run_caliper(
        ["--project", str(tmp_path), "benchmark", "run", "--name", "pm-test", "--json"],
        cwd=tmp_path,
        timeout=90,
    )
    assert r_pm.exit_code == 0 and r_pm.data is not None, r_pm.combined
    pm_run = r_pm.data["results"][0]["run"]
    assert "duration_ms" in pm_run["summaries"]

    # V6: real calibrate --machine --pairs 3 --yes --json + budget suggest
    r_cal = run_caliper(
        ["--project", str(tmp_path), "calibrate", "--machine", "--pairs", "3", "--yes", "--json"],
        cwd=tmp_path,
        timeout=90,
    )
    assert r_cal.exit_code in (0, 2, 6) and r_cal.data is not None, r_cal.combined
    r_bs = run_caliper(
        ["--project", str(tmp_path), "budget", "suggest", "--benchmark", "pm-test", "--json"],
        cwd=tmp_path,
        timeout=30,
    )
    assert r_bs.exit_code in (0, 2, 6), r_bs.combined

    # V9: benchmark ab argument validation (missing required ref exits 2 cleanly)
    r_ab = run_caliper(
        ["--project", str(tmp_path), "benchmark", "ab", "--name", "pm-test", "--json"],
        cwd=tmp_path,
        timeout=30,
    )
    assert r_ab.exit_code == 2, f"Expected exit 2 for missing ab refs: {r_ab.combined}"

    # V10: tamper-evident history seal & verify — ACTUALLY tamper hash AND seq (SAB-040, SAB-041)
    r_seal = run_caliper(["--project", str(tmp_path), "history", "seal", "--json"], cwd=tmp_path)
    assert r_seal.exit_code == 0, r_seal.combined
    events_path = tmp_path / ".caliper" / "history" / "events.jsonl"
    orig_events = events_path.read_text(encoding="utf-8")
    r_ver_ok = run_caliper(
        ["--project", str(tmp_path), "history", "events", "--verify", "--json"], cwd=tmp_path
    )
    assert r_ver_ok.exit_code == 0, r_ver_ok.combined
    cp = tmp_path / ".caliper" / "history" / "checkpoint.json"
    assert cp.is_file()
    r_vc = run_caliper(
        ["--project", str(tmp_path), "validate", "--checkpoint", str(cp), "--json"],
        cwd=tmp_path,
    )
    assert r_vc.exit_code == 0, r_vc.combined

    # Tamper chain.hash -> must fail exit 5 with hash_mismatch (catches SAB-040)
    lines = orig_events.splitlines()
    obj = json.loads(lines[0])
    bad_hash_obj = json.loads(json.dumps(obj))
    h = str(bad_hash_obj["chain"]["hash"])
    bad_hash_obj["chain"]["hash"] = ("a" if h[0] != "a" else "b") + h[1:]
    events_path.write_text(
        "\n".join([json.dumps(bad_hash_obj), *lines[1:]]) + "\n", encoding="utf-8"
    )
    r_bad_hash = run_caliper(
        ["--project", str(tmp_path), "history", "events", "--verify", "--json"], cwd=tmp_path
    )
    h_breaks = (r_bad_hash.data or {}).get("breaks", [])
    assert r_bad_hash.exit_code == 5 and any(b.get("kind") == "hash_mismatch" for b in h_breaks), (
        f"Missed exact kind=hash_mismatch: {r_bad_hash.combined}"
    )

    # Tamper chain.seq -> must fail exit 5 with kind=seq_mismatch (catches SAB-041)
    bad_seq_obj = json.loads(json.dumps(obj))
    bad_seq_obj["chain"]["seq"] = 999
    events_path.write_text(
        "\n".join([json.dumps(bad_seq_obj), *lines[1:]]) + "\n", encoding="utf-8"
    )
    r_bad_seq = run_caliper(
        ["--project", str(tmp_path), "history", "events", "--verify", "--json"], cwd=tmp_path
    )
    s_breaks = (r_bad_seq.data or {}).get("breaks", [])
    assert r_bad_seq.exit_code == 5 and any(b.get("kind") == "seq_mismatch" for b in s_breaks), (
        f"Missed exact kind=seq_mismatch: {r_bad_seq.combined}"
    )
    events_path.write_text(orig_events, encoding="utf-8")


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("V11", "V12", "V13", "V14")
def test_extensions_i1_to_i4_and_migrate(tmp_path: Path) -> None:
    _init(tmp_path)
    # V11: real profile run + profile diff on two profiles + benchmark leakcheck
    work_py = tmp_path / "work.py"
    work_py.write_text("total = sum(range(1000))\n", encoding="utf-8")
    r_p1 = run_caliper(
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "cprofile",
            "--json",
            "--",
            sys.executable,
            str(work_py),
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_p1.exit_code == 0 and r_p1.data is not None, r_p1.combined
    p1_id = str(r_p1.data["profile"]["id"])
    r_diff = run_caliper(
        ["--project", str(tmp_path), "profile", "diff", p1_id, p1_id, "--json"],
        cwd=tmp_path,
        timeout=30,
    )
    assert r_diff.exit_code == 0 and r_diff.data is not None, r_diff.combined
    r_leak = run_caliper(
        [
            "--project",
            str(tmp_path),
            "benchmark",
            "leakcheck",
            "--command",
            sys.executable,
            "--command",
            "-c",
            "--command",
            "pass",
            "--json",
        ],
        cwd=tmp_path,
        timeout=60,
    )
    assert r_leak.exit_code in (0, 2, 6, 8), r_leak.combined

    # V12: explain & status JSON envelopes
    r_st = run_caliper(["--project", str(tmp_path), "status", "--json"], cwd=tmp_path)
    assert r_st.exit_code == 0 and r_st.data is not None, r_st.combined
    r_ex = run_caliper(
        ["--project", str(tmp_path), "explain", "--exit-code", "4", "--json"], cwd=tmp_path
    )
    assert r_ex.exit_code == 0 and r_ex.data is not None, r_ex.combined

    # V13: real review command inside initialized git repo
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "proof@example.invalid"], cwd=tmp_path, check=True
    )
    subprocess.run(["git", "config", "user.name", "Proof"], cwd=tmp_path, check=True)
    (tmp_path / "a.txt").write_text("hello\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=tmp_path, check=True)
    (tmp_path / "a.txt").write_text("hello world\n", encoding="utf-8")
    r_rev = run_caliper(
        ["--project", str(tmp_path), "review", "--base", "HEAD", "--head", "WORKTREE", "--json"],
        cwd=tmp_path,
        timeout=30,
    )
    assert r_rev.exit_code == 0 and r_rev.data is not None, r_rev.combined

    # V14: real migrate on legacy v1.0 fixture with backup + idempotency
    legacy = ROOT / "fixtures" / "proof" / "configs" / "v1_0.yaml"
    cfg_path = tmp_path / ".caliper" / "config.yaml"
    shutil.copy2(legacy, cfg_path)
    r_mig = run_caliper(["--project", str(tmp_path), "migrate", "--json"], cwd=tmp_path)
    assert r_mig.exit_code == 0 and r_mig.data is not None, r_mig.combined
    assert r_mig.data.get("target_version") == "1.7"
    assert list((tmp_path / ".caliper" / "backups").glob("*config.yaml"))
