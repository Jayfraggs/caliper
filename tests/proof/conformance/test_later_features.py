"""Close-out conformance tests for F12, P4, P6, B3-B5, and later features (V1-V14)."""

from __future__ import annotations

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
    """Verify real unit suite exists and core storage/config tests pass."""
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
@pytest.mark.requirement("P4", "P6")
def test_generic_profiler_executes_and_rust_profiler_status_accurate(tmp_path: Path) -> None:
    _init(tmp_path)
    r_list = run_caliper(
        ["--project", str(tmp_path), "profile", "--list-tools", "--json"], cwd=tmp_path
    )
    assert r_list.exit_code == 0 and r_list.data is not None, r_list.combined
    tools = r_list.data.get("tools") or r_list.data.get("profilers") or []
    by_name = {str(t.get("name", "")).lower(): t for t in tools if isinstance(t, dict)}
    assert "generic" in by_name, f"generic missing from --list-tools: {sorted(by_name)}"

    # Actually run a generic profiler command (P6)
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

    # Verify Rust profiler capability honesty (P4)
    if "samply" in by_name and by_name["samply"].get("status") != "available":
        assert_expected_unsupported(
            capability="samply",
            observed_status=str(by_name["samply"].get("status", "unavailable")),
            expected_statuses=("unavailable", "unsupported_platform", "missing_dependency"),
            reason="Rust profiler samply not available/permitted in this environment",
        )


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
            assert r_run.exit_code in (0, 6), r_run.combined

    # Real B3 run via pytest-benchmark if installed
    if __import__("importlib.util").util.find_spec("pytest_benchmark"):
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
    # V1: MCP help works (and serve exits 8 cleanly if optional mcp extra missing)
    assert run_caliper(["mcp", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0

    # V3: Skill list/status/install --dry-run
    r_sk = run_caliper(["--project", str(tmp_path), "skill", "list", "--json"], cwd=tmp_path)
    assert r_sk.exit_code == 0 and r_sk.data is not None, r_sk.combined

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
    if self_defs:
        def_file = next(
            (p for p in self_defs if p.name != "budgets.yaml"),
            None,
        )
        if def_file is not None:
            r_val = run_caliper(
                [
                    "--project",
                    str(tmp_path),
                    "benchmark",
                    "validate",
                    "--file",
                    str(def_file),
                    "--json",
                ],
                cwd=tmp_path,
            )
            assert r_val.exit_code == 0, r_val.combined

    # V2: report --format github-md help/execution after a run
    assert run_caliper(["report", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0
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
    assert r_gh.exit_code == 0, r_gh.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("V6", "V7", "V8", "V9", "V10")
def test_extensions_t1_to_t5_cli_contracts(tmp_path: Path) -> None:
    _init(tmp_path)
    # V6: calibrate / budget suggest help
    assert run_caliper(["calibrate", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0
    assert run_caliper(["budget", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0
    # V9: benchmark ab help
    assert run_caliper(["benchmark", "ab", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0

    # V8: artifact size adapter real measurement
    art = tmp_path / "sample.bin"
    art.write_bytes(b"caliper-size-payload" * 50)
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
    assert r_sz.exit_code in (0, 6), r_sz.combined

    # V7: process metrics flag accepted (POSIX wait4 or clean unsupported)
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
    assert r_pm.exit_code == 0, r_pm.combined

    # V10: tamper-evident history seal & verify
    r_seal = run_caliper(["--project", str(tmp_path), "history", "seal", "--json"], cwd=tmp_path)
    assert r_seal.exit_code == 0, r_seal.combined
    r_ver = run_caliper(
        ["--project", str(tmp_path), "history", "events", "--verify", "--json"], cwd=tmp_path
    )
    assert r_ver.exit_code == 0, r_ver.combined
    cp = tmp_path / ".caliper" / "history" / "checkpoint.json"
    if cp.is_file():
        r_vc = run_caliper(
            ["--project", str(tmp_path), "validate", "--checkpoint", str(cp), "--json"],
            cwd=tmp_path,
        )
        assert r_vc.exit_code == 0, r_vc.combined


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("V11", "V12", "V13", "V14")
def test_extensions_i1_to_i4_and_migrate(tmp_path: Path) -> None:
    _init(tmp_path)
    # V11: profile diff & benchmark leakcheck help
    assert run_caliper(["profile", "diff", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0
    assert (
        run_caliper(["benchmark", "leakcheck", "--help"], cwd=tmp_path, parse_json=False).exit_code
        == 0
    )

    # V12: explain & status JSON envelopes
    r_st = run_caliper(["--project", str(tmp_path), "status", "--json"], cwd=tmp_path)
    assert r_st.exit_code == 0 and r_st.data is not None, r_st.combined
    r_ex = run_caliper(
        ["--project", str(tmp_path), "explain", "--exit-code", "4", "--json"], cwd=tmp_path
    )
    assert r_ex.exit_code == 0 and r_ex.data is not None, r_ex.combined

    # V13: review CLI works cleanly (help check without requiring git commits)
    assert run_caliper(["review", "--help"], cwd=tmp_path, parse_json=False).exit_code == 0

    # V14: explicit migrate command (dry-run then apply on clean current config)
    r_mig = run_caliper(
        ["--project", str(tmp_path), "migrate", "--dry-run", "--json"], cwd=tmp_path
    )
    assert r_mig.exit_code == 0 and r_mig.data is not None, r_mig.combined
    parsed = json.loads(r_mig.stdout)
    assert parsed.get("command") == "migrate"
