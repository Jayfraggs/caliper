"""Tests for P5 profiling engine, adapters, preservation, isolation, and config 1.2."""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from caliper.benchmarking import BenchmarkStore
from caliper.cli import app
from caliper.config import (
    CURRENT_CONFIG_VERSION,
    DEFAULT_MIGRATIONS,
    CaliperConfig,
    ConfigError,
    load_config,
)
from caliper.models import ExitCode
from caliper.profiling import (
    PROFILE_BENCHMARK_WARNING,
    ParseStatus,
    PerfAdapter,
    ProfileMode,
    ProfilerRegistry,
    ProfileStatus,
    PySpyAdapter,
    parse_folded_stacks,
)
from caliper.storage import JsonStorage, StorageError

runner = CliRunner()


def _init_proj(tmp_path: Path) -> None:
    res = runner.invoke(app, ["--project", str(tmp_path), "init"])
    assert res.exit_code == 0


def test_real_cprofile_and_byte_for_byte_preservation(tmp_path: Path) -> None:
    _init_proj(tmp_path)
    script = tmp_path / "work_cpu.py"
    script.write_text(
        "def hot_loop():\n"
        "    total = 0\n"
        "    for i in range(400000):\n"
        "        total += i * i\n"
        "    return total\n"
        "def cold_helper():\n"
        "    return 1\n"
        "cold_helper()\n"
        "hot_loop()\n",
        encoding="utf-8",
    )

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "cprofile",
            "--target",
            str(script),
            "--json",
        ],
    )
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    prof = payload["profile"]
    assert prof["status"] == "completed"
    assert prof["parse_status"] == "parsed"
    assert PROFILE_BENCHMARK_WARNING in prof["overhead_disclosure"]
    top_names = [f["name"] for f in prof["top_functions"][:5]]
    assert "hot_loop" in top_names

    # Verify original .prof file preserved byte-for-byte
    rel_raw = prof["original_output"][0]
    raw_file = tmp_path / ".caliper" / rel_raw
    assert raw_file.is_file()
    actual_sha = hashlib.sha256(raw_file.read_bytes()).hexdigest()
    assert actual_sha == prof["original_hashes"][rel_raw]

    # Verify Markdown report has unmissable warning
    md_text = Path(payload["report_markdown"]).read_text(encoding="utf-8")
    assert PROFILE_BENCHMARK_WARNING in md_text


def test_real_tracemalloc_allocation_hotspots(tmp_path: Path) -> None:
    _init_proj(tmp_path)
    script = tmp_path / "work_mem.py"
    script.write_text(
        "def alloc_big():\n"
        "    return [b'x' * 1024 for _ in range(1500)]\n"
        "LIVE_DATA = alloc_big()\n",
        encoding="utf-8",
    )

    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "tracemalloc",
            "--mode",
            "allocation",
            "--target",
            str(script),
            "--json",
        ],
    )
    assert res.exit_code == 0
    prof = json.loads(res.stdout)["profile"]
    assert prof["status"] == "completed"
    assert prof["peak_memory_bytes"] > 500_000
    assert prof["allocation_hotspots"]
    assert any("work_mem.py" in h["location"] for h in prof["allocation_hotspots"])


@pytest.mark.realtool
def test_real_node_cpuprof(tmp_path: Path) -> None:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    _init_proj(tmp_path)
    js = tmp_path / "work.js"
    js.write_text(
        "function spin() { let s = 0; for (let i = 0; i < 2e7; i++) s += i; return s; }\nspin();\n",
        encoding="utf-8",
    )
    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "node-cpuprof",
            "--target",
            str(js),
            "--json",
        ],
    )
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    prof = payload["profile"]
    assert prof["status"] == "completed"
    assert prof["parse_status"] == "parsed"
    analysis = payload["analysis"]
    assert analysis["profile_id"] == prof["id"]
    for key in ("observed", "inference", "hypothesis", "recommendation"):
        assert analysis[key], f"Missing analysis section {key!r}"
        assert all(item["profile_id"] == prof["id"] for item in analysis[key])
    report_json = json.loads(Path(payload["report_json"]).read_text(encoding="utf-8"))
    assert report_json["analysis"]["profile_id"] == prof["id"]
    report_md = Path(payload["report_markdown"]).read_text(encoding="utf-8")
    assert "## Analysis Findings" in report_md
    for heading in ("### Observed", "### Inference", "### Hypothesis", "### Recommendation"):
        assert heading in report_md
    assert prof["id"] in report_md


def test_pyspy_and_perf_fixtures_and_permission_errors(tmp_path: Path) -> None:
    # py-spy speedscope fixture
    ss_path = tmp_path / "pyspy.speedscope.json"
    ss_path.write_text(
        json.dumps(
            {
                "shared": {"frames": [{"name": "compute", "file": "app.py"}]},
                "profiles": [{"samples": [[0], [0], [0]]}],
            }
        ),
        encoding="utf-8",
    )
    pyspy = PySpyAdapter()
    parsed = pyspy.parse("", "", {"speedscope": ss_path})
    assert parsed.parse_status == ParseStatus.PARSED
    assert parsed.top_functions[0].name == "compute"

    # py-spy permission error -> permission_error=True (not unavailable)
    perm = pyspy.parse("", "Error: ptrace Operation not permitted", {"speedscope": ss_path})
    assert perm.metadata.get("permission_error") is True

    # perf folded stacks & paranoid error
    folded = parse_folded_stacks("main;hot_fn 42\nmain;other 8\n")
    assert folded[0].name == "hot_fn"
    assert folded[0].call_count == 42

    perf = PerfAdapter()
    perm_perf = perf.parse("", "Permission error: perf_event_paranoid=2", {})
    assert perm_perf.metadata.get("permission_error") is True


def test_directory_target_ambiguous_does_not_execute(tmp_path: Path) -> None:
    _init_proj(tmp_path)
    src = tmp_path / "src"
    src.mkdir()
    canary = tmp_path / "RAN_UNEXPECTEDLY"
    (src / "main.py").write_text(f"open({str(canary)!r}, 'w').write('x')\n", encoding="utf-8")

    res = runner.invoke(
        app, ["--project", str(tmp_path), "profile", "--target", str(src), "--json"]
    )
    assert res.exit_code == 0
    data = json.loads(res.stdout)
    assert data["executed"] is False
    assert not canary.exists()


def test_unavailable_profiler_exits_8_and_profile_rejected_in_compare(tmp_path: Path) -> None:
    _init_proj(tmp_path)
    reg = ProfilerRegistry()
    # Force unavailable tool via CLI if absent, or monkeypatch
    res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--tool",
            "samply",
            "--",
            sys.executable,
            "-c",
            "pass",
        ],
    )
    if shutil.which("samply") is None:
        assert res.exit_code == int(ExitCode.TOOL_UNAVAILABLE)

    # Profile IDs must be rejected by BenchmarkStore / compare
    store = BenchmarkStore(JsonStorage(tmp_path / ".caliper"))
    with pytest.raises(StorageError, match="not a benchmark run"):
        store.get_run("prof-123456")

    res_cmp = runner.invoke(
        app, ["--project", str(tmp_path), "benchmark", "compare", "prof-123456", "run-999"]
    )
    assert res_cmp.exit_code != 0
    _ = (reg, ProfileMode, ProfileStatus)


def test_config_1_1_to_1_2_migration_and_preserve_output_validation(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    backup_dir = tmp_path / "backups"
    v11 = {
        "schema_version": "1.1",
        "project": {"name": "demo"},
        "custom": {"keep": 1},
    }
    cfg_path.write_text(yaml.safe_dump(v11), encoding="utf-8")
    migrated, applied, bkp = DEFAULT_MIGRATIONS.migrate_file(
        cfg_path, backup_dir, CURRENT_CONFIG_VERSION
    )
    assert applied == ["1.1->1.2", "1.2->1.3", "1.3->1.4", "1.4->1.5", "1.5->1.6", "1.6->1.7"]
    assert bkp is not None and bkp.is_file()
    assert migrated["custom"] == {"keep": 1}
    assert migrated["profiling"]["preserve_original_output"] is True

    # preserve_original_output: false is rejected
    bad_cfg = tmp_path / "bad_cfg.yaml"
    bad_data = CaliperConfig().model_dump(mode="json")
    bad_data["profiling"]["preserve_original_output"] = False
    bad_cfg.write_text(yaml.safe_dump(bad_data), encoding="utf-8")
    with pytest.raises(ConfigError, match="preserve_original_output"):
        load_config(bad_cfg)


def test_profile_and_regression_fx2_parity_flags(tmp_path: Path) -> None:
    _init_proj(tmp_path)

    # --capabilities --json returns registry metadata
    cap_res = runner.invoke(
        app, ["--project", str(tmp_path), "profile", "--capabilities", "--json"]
    )
    assert cap_res.exit_code == 0
    cap_data = json.loads(cap_res.stdout)
    assert cap_data["command"] == "profile.capabilities"
    assert any(a["name"] == "cprofile" and "cpu" in a["modes"] for a in cap_data["adapters"])

    # --adapter alias works and unsupported mode for available tool exits 2 (not 8)
    bad_mode = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--adapter",
            "cprofile",
            "--mode",
            "memory",
            "--",
            sys.executable,
            "-c",
            "pass",
        ],
    )
    assert bad_mode.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)
    assert "Supported modes" in bad_mode.output

    # Conflicting --all + --benchmark and --strict + --policy fail -> exit 2
    c1 = runner.invoke(
        app,
        ["--project", str(tmp_path), "regression", "--all", "--benchmark", "demo"],
    )
    assert c1.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)
    c2 = runner.invoke(
        app,
        ["--project", str(tmp_path), "regression", "--strict", "--policy", "warning"],
    )
    assert c2.exit_code == int(ExitCode.INVALID_ARGS_OR_CONFIG)

    # --latest works after running one profile
    work_py = tmp_path / "work.py"
    work_py.write_text("sum(range(1000))\n", encoding="utf-8")
    prof_res = runner.invoke(
        app,
        [
            "--project",
            str(tmp_path),
            "profile",
            "--adapter",
            "cprofile",
            "--mode",
            "cpu",
            "--json",
            "--",
            sys.executable,
            str(work_py),
        ],
    )
    assert prof_res.exit_code == 0, prof_res.stdout + prof_res.output
    prof_id = json.loads(prof_res.stdout)["profile"]["id"]
    latest_res = runner.invoke(app, ["--project", str(tmp_path), "profile", "--latest", "--json"])
    assert latest_res.exit_code == 0
    assert json.loads(latest_res.stdout)["profile"]["id"] == prof_id
