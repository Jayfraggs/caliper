"""X2 end-to-end black-box scenario matrix (steps 1-17) across all 8 languages (D-51/D-54)."""

from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.cli_runner import CliResult, run_caliper, snapshot_tree
from proof.fixtures import build_fixture, load_fixture, resolve_argv
from proof.helpers import assert_expected_unsupported, evidence, mark_not_applicable

ROOT = Path(__file__).resolve().parents[3]
FIXTURES_ROOT = ROOT / "fixtures" / "proof"
ORACLES_PATH = ROOT / "proof" / "oracles.yaml"
ALL_LANGS = ("python", "javascript", "typescript", "java", "csharp", "cpp", "go", "rust")

DETECT_ECOSYSTEM = {
    "python": "python",
    "javascript": "javascript",
    "typescript": "typescript",
    "java": "java",
    "csharp": "dotnet",
    "cpp": "cpp",
    "go": "go",
    "rust": "rust",
}


def _norm_os() -> str:
    s = platform.system().lower()
    if s.startswith("linux"):
        return "linux"
    if s.startswith("win"):
        return "windows"
    if s.startswith("darwin"):
        return "macos"
    return s


def _load_oracle(lang: str) -> dict[str, Any]:
    data = yaml.safe_load(ORACLES_PATH.read_text(encoding="utf-8"))
    plat = data["platforms"].get(_norm_os(), {})
    if plat.get("measured") and lang in plat.get("fixtures", {}):
        return dict(plat["fixtures"][lang])
    # Conservative uncalibrated fallback until CI measures Windows/macOS
    return {
        "startup_overhead_ms": {"median": 80.0, "p95": 150.0, "p99": 200.0},
        "spin_ms_fast": 300 if lang in ("go", "rust", "cpp") else 1000,
        "spin_ms_slow": 900 if lang in ("go", "rust", "cpp") else 3000,
        "derived_fast_upper_ms": 1500.0,
        "derived_slow_upper_ms": 4000.0,
    }


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform == "win32":
        proc = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        )
        return str(pid) in proc.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # Treat Linux zombie processes as dead
    stat_path = Path(f"/proc/{pid}/stat")
    if stat_path.is_file():
        try:
            parts = stat_path.read_text(encoding="utf-8").split()
            if len(parts) >= 3 and parts[2] == "Z":
                return False
        except OSError:
            return False
    return True


def _write_def(project: Path, name: str, payload: dict[str, Any]) -> Path:
    defs_dir = project / ".caliper" / "benchmarks" / "definitions"
    defs_dir.mkdir(parents=True, exist_ok=True)
    path = defs_dir / f"{name}.yaml"
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return path


def _count_lines(path: Path) -> int:
    if not path.is_file():
        return 0
    return sum(1 for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip())


def _extract_run_id(res: CliResult) -> str | None:
    if not res.data:
        return None
    results = res.data.get("results")
    if isinstance(results, list) and results and isinstance(results[0], dict):
        run_obj = results[0].get("run")
        if isinstance(run_obj, dict) and run_obj.get("id"):
            return str(run_obj["id"])
    runs = res.data.get("runs")
    if isinstance(runs, list) and runs and isinstance(runs[0], dict):
        return str(runs[0].get("benchmark_id") or runs[0].get("run_id") or runs[0].get("id") or "")
    for key in ("benchmark_id", "run_id", "id"):
        if res.data.get(key):
            return str(res.data[key])
    return None


@dataclass
class ScenarioState:
    lang: str
    project: Path
    detect_dir: Path
    argv: list[str]
    oracle: dict[str, Any]
    counter_fast: Path
    counter_aa: Path
    counter_slow: Path
    counter_corr: Path
    hang_pids_file: Path
    results: dict[str, CliResult] = field(default_factory=dict)
    snap_before_inspect: dict[str, bytes] = field(default_factory=dict)
    snap_after_inspect: dict[str, bytes] = field(default_factory=dict)
    fast_run_id: str | None = None
    aa_run_id: str | None = None
    slow_run_id: str | None = None
    fast_count: int = 0
    aa_count: int = 0
    slow_count: int = 0
    corr_count: int = 0
    hang_pids: dict[str, int] = field(default_factory=dict)
    report_run1: str = ""
    report_run2: str = ""


def _build_scenario(lang: str, base_tmp: Path) -> ScenarioState:
    src_fx = FIXTURES_ROOT / lang
    src_detect = FIXTURES_ROOT / f"{lang}-detect"
    project = base_tmp / f"proj-{lang}"
    detect_dir = base_tmp / f"detect-{lang}"
    shutil.copytree(src_fx, project, ignore=shutil.ignore_patterns("target", "build", "bin", "obj"))
    shutil.copytree(src_detect, detect_dir)

    manifest = load_fixture(project)
    build_fixture(project, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), project)
    oracle = _load_oracle(lang)

    state = ScenarioState(
        lang=lang,
        project=project,
        detect_dir=detect_dir,
        argv=argv,
        oracle=oracle,
        counter_fast=base_tmp / f"{lang}-fast.counter",
        counter_aa=base_tmp / f"{lang}-aa.counter",
        counter_slow=base_tmp / f"{lang}-slow.counter",
        counter_corr=base_tmp / f"{lang}-corr.counter",
        hang_pids_file=base_tmp / f"{lang}-hang.pids",
    )

    # Step 1: init
    state.results["init"] = run_caliper(["--project", str(project), "init", "--json"], cwd=project)

    # Step 2: inspect (read-only + S1 canary on *-detect)
    state.snap_before_inspect = snapshot_tree(detect_dir)
    state.results["inspect"] = run_caliper(
        ["--project", str(detect_dir), "inspect", "--json"], cwd=detect_dir
    )
    state.results["inspect_deep"] = run_caliper(
        ["--project", str(detect_dir), "inspect", "--deep", "--json"], cwd=detect_dir
    )
    state.snap_after_inspect = snapshot_tree(detect_dir)

    # Step 3: benchmark new + validate + invalid def
    state.results["bench_new"] = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "new",
            "--name",
            "scaffold-demo",
            "--adapter",
            "generic",
            "--command",
            argv[0],
            "--json",
        ],
        cwd=project,
    )
    spin_fast = int(oracle["spin_ms_fast"])
    spin_slow = int(oracle["spin_ms_slow"])
    # Use 10 iterations + 2 warmup for balanced speed & statistical power
    # (recorded for X2 runtime budget)
    iters = 10
    warmup = 2

    fast_def = {
        "schema_version": "1.0",
        "name": f"{lang}-fast",
        "category": "microbenchmark",
        "adapter": "generic",
        "command": argv,
        "env": {
            "CALIPER_PROOF_MODE": "spin",
            "CALIPER_PROOF_SPIN_MS": str(spin_fast),
            "CALIPER_PROOF_COUNTER_FILE": str(state.counter_fast),
        },
        "correctness_command": argv,
        "warmup_iterations": warmup,
        "measurement_iterations": iters,
        "minimum_samples": iters,
    }
    _write_def(project, f"{lang}-fast", fast_def)
    state.results["validate_ok"] = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "validate",
            "--file",
            str(project / ".caliper" / "benchmarks" / "definitions" / f"{lang}-fast.yaml"),
            "--json",
        ],
        cwd=project,
    )
    bad_def = base_tmp / f"{lang}-bad.yaml"
    bad_def.write_text(
        yaml.safe_dump({"schema_version": "1.0", "name": "bad-def", "command": []}),
        encoding="utf-8",
    )
    state.results["validate_bad"] = run_caliper(
        ["--project", str(project), "benchmark", "validate", "--file", str(bad_def), "--json"],
        cwd=project,
    )

    # Step 4: fast run (iteration count oracle via counter file)
    run_env = {"CALIPER_PROOF_SPIN_MS": str(spin_fast)}
    state.results["run_fast"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-fast", "--json"],
        cwd=project,
        env=run_env,
        timeout=240.0,
    )
    state.fast_run_id = _extract_run_id(state.results["run_fast"])
    state.fast_count = _count_lines(state.counter_fast)

    # Step 5: baseline create/list/refuse replace
    if state.fast_run_id:
        state.results["baseline_create"] = run_caliper(
            [
                "--project",
                str(project),
                "baseline",
                "create",
                state.fast_run_id,
                "--label",
                "main",
                "--json",
            ],
            cwd=project,
        )
        state.results["baseline_list"] = run_caliper(
            ["--project", str(project), "baseline", "list", "--name", f"{lang}-fast", "--json"],
            cwd=project,
        )
        state.results["baseline_dup"] = run_caliper(
            [
                "--project",
                str(project),
                "baseline",
                "create",
                state.fast_run_id,
                "--label",
                "main",
                "--json",
            ],
            cwd=project,
        )

    # Budget file: generous 10% warning / 25% failure for 3x slowdown assertions
    budget_file = project / ".caliper" / "budgets.yaml"
    budget_file.write_text(
        yaml.safe_dump(
            {
                "version": "1.0",
                "performance_budgets": [
                    {
                        "benchmark": f"{lang}-fast",
                        "metric": "duration_ms",
                        "direction": "lower_is_better",
                        "warning_pct": 10.0,
                        "failure_pct": 25.0,
                        "min_samples": iters,
                    }
                ],
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )

    # Step 6: A/A run & compare (same definition name, different counter file)
    aa_def = dict(fast_def)
    aa_def["env"] = {
        "CALIPER_PROOF_MODE": "spin",
        "CALIPER_PROOF_SPIN_MS": str(spin_fast),
        "CALIPER_PROOF_COUNTER_FILE": str(state.counter_aa),
    }
    _write_def(project, f"{lang}-fast", aa_def)
    state.results["run_aa"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-fast", "--json"],
        cwd=project,
        timeout=240.0,
    )
    state.aa_run_id = _extract_run_id(state.results["run_aa"])
    state.aa_count = _count_lines(state.counter_aa)
    if state.fast_run_id and state.aa_run_id:
        state.results["compare_aa"] = run_caliper(
            [
                "--project",
                str(project),
                "compare",
                "--baseline",
                state.fast_run_id,
                "--candidate",
                state.aa_run_id,
                "--budget",
                str(budget_file),
                "--policy",
                "fail",
                "--json",
            ],
            cwd=project,
        )

    # Step 7: 3x slowdown run & compare (same definition name, with budget AND without budget)
    slow_def = dict(fast_def)
    slow_def["env"] = {
        "CALIPER_PROOF_MODE": "spin",
        "CALIPER_PROOF_SPIN_MS": str(spin_slow),
        "CALIPER_PROOF_COUNTER_FILE": str(state.counter_slow),
    }
    _write_def(project, f"{lang}-fast", slow_def)
    state.results["run_slow"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-fast", "--json"],
        cwd=project,
        timeout=300.0,
    )
    state.slow_run_id = _extract_run_id(state.results["run_slow"])
    state.slow_count = _count_lines(state.counter_slow)
    if state.fast_run_id and state.slow_run_id:
        state.results["compare_slow_budget"] = run_caliper(
            [
                "--project",
                str(project),
                "compare",
                "--baseline",
                state.fast_run_id,
                "--candidate",
                state.slow_run_id,
                "--budget",
                str(budget_file),
                "--policy",
                "fail",
                "--json",
            ],
            cwd=project,
        )
        no_budget = base_tmp / f"{lang}-empty-budget.yaml"
        no_budget.write_text('version: "1.0"\nperformance_budgets: []\n', encoding="utf-8")
        state.results["compare_slow_nobudget"] = run_caliper(
            [
                "--project",
                str(project),
                "compare",
                "--baseline",
                state.fast_run_id,
                "--candidate",
                state.slow_run_id,
                "--budget",
                str(no_budget),
                "--policy",
                "fail",
                "--json",
            ],
            cwd=project,
        )
        # Step 8: improvement (slow baseline vs fast candidate)
        state.results["compare_improvement"] = run_caliper(
            [
                "--project",
                str(project),
                "compare",
                "--baseline",
                state.slow_run_id,
                "--candidate",
                state.fast_run_id,
                "--budget",
                str(budget_file),
                "--policy",
                "fail",
                "--json",
            ],
            cwd=project,
        )

    # Step 9: correctness gate failure blocks measurement
    corr_def = {
        "schema_version": "1.0",
        "name": f"{lang}-corrfail",
        "category": "microbenchmark",
        "adapter": "generic",
        "command": argv,
        "env": {
            "CALIPER_PROOF_MODE": "spin",
            "CALIPER_PROOF_SPIN_MS": "10",
            "CALIPER_PROOF_COUNTER_FILE": str(state.counter_corr),
        },
        "correctness_command": [sys.executable, "-c", "import sys; sys.exit(1)"],
        "warmup_iterations": 1,
        "measurement_iterations": 5,
    }
    _write_def(project, f"{lang}-corrfail", corr_def)
    state.results["run_corrfail"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-corrfail", "--json"],
        cwd=project,
    )
    state.corr_count = _count_lines(state.counter_corr)

    # Step 10: crash after N
    crash_counter = base_tmp / f"{lang}-crash.counter"
    crash_def = {
        "schema_version": "1.0",
        "name": f"{lang}-crash",
        "category": "microbenchmark",
        "adapter": "generic",
        "command": argv,
        "env": {
            "CALIPER_PROOF_MODE": "crash",
            "CALIPER_PROOF_SPIN_MS": "10",
            "CALIPER_PROOF_COUNTER_FILE": str(crash_counter),
            "CALIPER_PROOF_CRASH_AFTER": "3",
        },
        "warmup_iterations": 0,
        "measurement_iterations": 5,
    }
    _write_def(project, f"{lang}-crash", crash_def)
    state.results["run_crash"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-crash", "--json"],
        cwd=project,
    )

    # Step 11: hang timeout + orphan check
    hang_def = {
        "schema_version": "1.0",
        "name": f"{lang}-hang",
        "category": "microbenchmark",
        "adapter": "generic",
        "command": argv,
        "env": {
            "CALIPER_PROOF_MODE": "hang",
            "CALIPER_PROOF_PIDS_FILE": str(state.hang_pids_file),
        },
        "warmup_iterations": 0,
        "measurement_iterations": 1,
    }
    _write_def(project, f"{lang}-hang", hang_def)
    state.results["run_hang"] = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "--name",
            f"{lang}-hang",
            "--timeout",
            "2",
            "--json",
        ],
        cwd=project,
        timeout=30.0,
    )
    if state.hang_pids_file.is_file():
        try:
            state.hang_pids = json.loads(state.hang_pids_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            state.hang_pids = {}
    time.sleep(0.2)

    # Step 12: insufficient samples
    state.results["run_insuff"] = run_caliper(
        [
            "--project",
            str(project),
            "benchmark",
            "--name",
            f"{lang}-fast",
            "--iterations",
            "2",
            "--warmup",
            "0",
            "--json",
        ],
        cwd=project,
    )

    # Step 13: build failure (size adapter with failing build_command)
    buildfail_def = {
        "schema_version": "1.0",
        "name": f"{lang}-buildfail",
        "category": "artifact",
        "adapter": "size",
        "command": [sys.executable, "-c", "print('noop')"],
        "build_command": [sys.executable, "-c", "import sys; sys.exit(2)"],
        "artifacts": [{"name": "missing", "path": "nonexistent.bin", "measure": "bytes"}],
    }
    _write_def(project, f"{lang}-buildfail", buildfail_def)
    state.results["run_buildfail"] = run_caliper(
        ["--project", str(project), "benchmark", "--name", f"{lang}-buildfail", "--json"],
        cwd=project,
    )

    # Step 14: profile capabilities + supported profiler run
    state.results["profile_caps"] = run_caliper(
        ["--project", str(project), "profile", "--capabilities", "--json"],
        cwd=project,
    )
    if lang == "python":
        state.results["profile_cpu"] = run_caliper(
            [
                "--project",
                str(project),
                "profile",
                "--target",
                str(project / "proofbin.py"),
                "--tool",
                "cprofile",
                "--mode",
                "cpu",
                "--json",
            ],
            cwd=project,
            env={"CALIPER_PROOF_MODE": "hot", "CALIPER_PROOF_SPIN_MS": "250"},
        )
        state.results["profile_mem"] = run_caliper(
            [
                "--project",
                str(project),
                "profile",
                "--target",
                str(project / "proofbin.py"),
                "--tool",
                "tracemalloc",
                "--mode",
                "memory",
                "--json",
            ],
            cwd=project,
            env={"CALIPER_PROOF_MODE": "alloc", "CALIPER_PROOF_ALLOC_MB": "16"},
        )
    elif lang == "javascript":
        state.results["profile_cpu"] = run_caliper(
            [
                "--project",
                str(project),
                "profile",
                "--target",
                str(project / "proofbin.mjs"),
                "--tool",
                "node-cpuprof",
                "--mode",
                "cpu",
                "--json",
            ],
            cwd=project,
            env={"CALIPER_PROOF_MODE": "hot", "CALIPER_PROOF_SPIN_MS": "250"},
        )

    # Step 16: deterministic report (run twice and compare)
    if state.fast_run_id:
        r1 = run_caliper(
            [
                "--project",
                str(project),
                "report",
                "--kind",
                "run",
                "--id",
                state.fast_run_id,
                "--format",
                "markdown",
                "--json",
            ],
            cwd=project,
        )
        r2 = run_caliper(
            [
                "--project",
                str(project),
                "report",
                "--kind",
                "run",
                "--id",
                state.fast_run_id,
                "--format",
                "markdown",
                "--json",
            ],
            cwd=project,
        )
        state.results["report_run"] = r1
        state.report_run1 = r1.stdout
        state.report_run2 = r2.stdout

    # Step 17: history runs & regressions
    state.results["history_runs"] = run_caliper(
        ["--project", str(project), "history", "runs", "--json"], cwd=project
    )
    state.results["history_regressions"] = run_caliper(
        ["--project", str(project), "history", "regressions", "--json"], cwd=project
    )
    state.results["validate_store"] = run_caliper(
        ["--project", str(project), "validate", "--json"], cwd=project
    )
    return state


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    if "scenario" in metafunc.fixturenames:
        opt = str(metafunc.config.getoption("--proof-language", default="none"))
        langs = (opt,) if opt in ALL_LANGS else ALL_LANGS
        metafunc.parametrize("scenario", langs, indirect=True)


@pytest.fixture(scope="session")
def scenario(
    request: pytest.FixtureRequest,
    tmp_path_factory: pytest.TempPathFactory,
) -> ScenarioState:
    lang = str(request.param)
    cache: dict[str, ScenarioState] = request.config.stash.get(_CACHE_KEY, {})
    if lang not in cache:
        base = request.config.stash.get(_BASE_KEY, None)
        if base is None:
            base = tmp_path_factory.mktemp("x2-scenarios")
            request.config.stash[_BASE_KEY] = base
        cache[lang] = _build_scenario(lang, base)
        request.config.stash[_CACHE_KEY] = cache
    return cache[lang]


_CACHE_KEY: pytest.StashKey[dict[str, ScenarioState]] = pytest.StashKey()
_BASE_KEY: pytest.StashKey[Path] = pytest.StashKey()


@pytest.mark.proof
@pytest.mark.requirement("F7", "F8", "S1")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step01_02_init_inspect_readonly_and_s1_canary(scenario: ScenarioState) -> None:
    init_res = scenario.results["init"]
    evidence("init", init_res.exit_code, init_res.combined[:300])
    assert init_res.exit_code == 0, init_res.combined

    insp = scenario.results["inspect"]
    deep = scenario.results["inspect_deep"]
    evidence("inspect", insp.exit_code, insp.combined[:400])
    assert insp.exit_code == 0, insp.combined
    assert deep.exit_code == 0, deep.combined
    assert scenario.snap_before_inspect == scenario.snap_after_inspect, (
        "inspect modified project filesystem"
    )
    assert not (scenario.detect_dir / "CALIPER_CANARY_EXECUTED").exists(), (
        "S1 violation: inspect executed project canary code"
    )
    expected_eco = DETECT_ECOSYSTEM[scenario.lang]
    raw_txt = (insp.stdout + deep.stdout).lower()
    assert expected_eco in raw_txt, f"Expected ecosystem {expected_eco!r} in inspect output"


@pytest.mark.proof
@pytest.mark.requirement("B1", "F5")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step03_define_validate_and_reject_invalid(scenario: ScenarioState) -> None:
    new_res = scenario.results["bench_new"]
    ok_res = scenario.results["validate_ok"]
    bad_res = scenario.results["validate_bad"]
    evidence("benchmark validate", bad_res.exit_code, bad_res.combined[:300])
    assert new_res.exit_code == 0, new_res.combined
    assert ok_res.exit_code == 0, ok_res.combined
    assert bad_res.exit_code == 2, f"Expected exit 2 on invalid def, got {bad_res.exit_code}"


@pytest.mark.proof
@pytest.mark.requirement("B2", "B6", "B7", "B13")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.timing_sensitive
def test_step04_run_counter_raw_validate_and_oracle(scenario: ScenarioState) -> None:
    res = scenario.results["run_fast"]
    evidence("benchmark run fast", res.exit_code, res.combined[:400])
    assert res.exit_code == 0, res.combined
    assert scenario.fast_run_id, f"Missing run_id in {res.data}"
    # Iteration oracle: counter = 1 (correctness) + 2 (warmup) + 10 (measurement) = 13
    assert scenario.fast_count == 13, f"Expected 13 executions, saw {scenario.fast_count}"
    val_res = scenario.results["validate_store"]
    assert val_res.exit_code == 0, val_res.combined

    run_obj = (
        res.data["results"][0]["run"]
        if res.data and isinstance(res.data.get("results"), list) and res.data["results"]
        else {}
    )
    assert run_obj.get("status") == "completed"
    med = float(run_obj["summaries"]["duration_ms"]["median"])
    spin_ms = float(scenario.oracle["spin_ms_fast"])
    upper_ms = float(scenario.oracle["derived_fast_upper_ms"])
    assert med >= spin_ms, f"{scenario.lang} median {med:.2f}ms < spin_ms {spin_ms:.2f}ms"
    assert med <= upper_ms, f"{scenario.lang} median {med:.2f}ms > oracle upper {upper_ms:.2f}ms"


@pytest.mark.proof
@pytest.mark.requirement("B10", "G1")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step05_baseline_create_list_and_refuse_replace(scenario: ScenarioState) -> None:
    create_res = scenario.results.get("baseline_create")
    list_res = scenario.results.get("baseline_list")
    dup_res = scenario.results.get("baseline_dup")
    assert create_res and create_res.exit_code == 0, (
        create_res.combined if create_res else "missing"
    )
    assert list_res and list_res.exit_code == 0 and "main" in list_res.stdout
    assert dup_res and dup_res.exit_code != 0, (
        "Expected duplicate baseline without --replace to fail"
    )


@pytest.mark.proof
@pytest.mark.requirement("G2", "G3")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.timing_sensitive
def test_step06_aa_never_fails(scenario: ScenarioState) -> None:
    cmp_res = scenario.results.get("compare_aa")
    assert cmp_res and cmp_res.exit_code == 0, cmp_res.combined if cmp_res else "missing"
    verdict = str((cmp_res.data or {}).get("results", [{}])[0].get("verdict") or "")
    evidence("compare A/A", cmp_res.exit_code, f"verdict={verdict}")
    assert verdict in ("PASS", "INCONCLUSIVE", "WARNING"), f"Unexpected A/A verdict: {verdict}"


@pytest.mark.proof
@pytest.mark.requirement("G2", "G5", "G6", "G7")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.timing_sensitive
def test_step07_08_slowdown_3x_and_improvement(scenario: ScenarioState) -> None:
    slow_b = scenario.results.get("compare_slow_budget")
    slow_nb = scenario.results.get("compare_slow_nobudget")
    imp = scenario.results.get("compare_improvement")
    assert slow_b is not None and slow_nb is not None and imp is not None
    v_budget = str((slow_b.data or {}).get("results", [{}])[0].get("verdict") or "")
    v_nobudget = str((slow_nb.data or {}).get("results", [{}])[0].get("verdict") or "")
    v_imp = str((imp.data or {}).get("results", [{}])[0].get("verdict") or "")
    evidence("compare 3x", slow_b.exit_code, f"budget={v_budget} nobudget={v_nobudget} imp={v_imp}")
    assert slow_b.exit_code == 4 and v_budget == "FAIL"
    assert v_nobudget != "FAIL" and v_nobudget in ("WARNING", "PASS", "INCONCLUSIVE")
    assert imp.exit_code == 0 and v_imp == "PASS"


@pytest.mark.proof
@pytest.mark.requirement("B11")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step09_correctness_gate_blocks_measurement(scenario: ScenarioState) -> None:
    res = scenario.results["run_corrfail"]
    evidence("corrfail", res.exit_code, f"counter={scenario.corr_count} out={res.combined[:200]}")
    assert res.exit_code == 5, f"Expected exit 5 on correctness failure, got {res.exit_code}"
    assert scenario.corr_count == 0, f"Measurement ran {scenario.corr_count} times after fail"


@pytest.mark.proof
@pytest.mark.requirement("B11")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step10_crash_never_completed(scenario: ScenarioState) -> None:
    res = scenario.results["run_crash"]
    evidence("crash", res.exit_code, res.combined[:300])
    assert res.exit_code != 0
    runs = (res.data or {}).get("runs", [])
    if runs:
        assert runs[0].get("status") != "completed"


@pytest.mark.proof
@pytest.mark.requirement("B11", "S9", "F11")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step11_timeout_kills_process_tree_no_orphans(scenario: ScenarioState) -> None:
    res = scenario.results["run_hang"]
    evidence("hang", res.exit_code, f"pids={scenario.hang_pids} out={res.combined[:200]}")
    assert res.exit_code == 3, f"Expected exit 3 on timeout, got {res.exit_code}"
    for key in ("parent_pid", "grandchild_pid"):
        pid = int(scenario.hang_pids.get(key, 0))
        if pid > 0:
            assert not _pid_alive(pid), f"S9 orphan leak: {key}={pid} still alive after timeout"


@pytest.mark.proof
@pytest.mark.requirement("B11")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step12_13_insufficient_samples_and_build_failure(scenario: ScenarioState) -> None:
    insuff = scenario.results["run_insuff"]
    bfail = scenario.results["run_buildfail"]
    evidence("insuff/buildfail", insuff.exit_code, f"buildfail={bfail.exit_code}")
    assert insuff.exit_code == 6, f"Expected exit 6 on insufficient_samples, got {insuff.exit_code}"
    assert bfail.exit_code != 0, "Failing build_command must not succeed"


@pytest.mark.proof
@pytest.mark.requirement("P1", "P2", "P3", "P5", "P7", "P8", "P9", "A1", "A2")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step14_profile_and_expected_unsupported(scenario: ScenarioState) -> None:
    caps = scenario.results["profile_caps"]
    assert caps.exit_code == 0, caps.combined
    if scenario.lang == "python":
        cpu = scenario.results["profile_cpu"]
        mem = scenario.results["profile_mem"]
        evidence("profile python", cpu.exit_code, cpu.combined[:300])
        assert cpu.exit_code == 0, cpu.combined
        assert mem.exit_code == 0, mem.combined
        prof_cpu = (cpu.data or {}).get("profile", {})
        top_fns = prof_cpu.get("top_functions", [])
        assert top_fns and top_fns[0].get("name") == "proof_hot", f"Top fn was {top_fns[:2]}"
        assert prof_cpu.get("original_hashes"), "Missing original profiler output hash"
        assert prof_cpu.get("overhead_disclosure"), "Missing overhead disclosure"
        prof_mem = (mem.data or {}).get("profile", {})
        assert (prof_mem.get("peak_memory_bytes") or 0) >= 15 * 1024 * 1024
    elif scenario.lang == "javascript":
        cpu = scenario.results["profile_cpu"]
        evidence("profile node", cpu.exit_code, cpu.combined[:300])
        assert cpu.exit_code == 0, cpu.combined
        prof_cpu = (cpu.data or {}).get("profile", {})
        assert prof_cpu.get("original_hashes"), "Missing original profiler output hash"
    else:
        assert_expected_unsupported(
            capability=f"x2-default-profiler-{scenario.lang}",
            observed_status="unsupported",
            reason=(
                f"No built-in zero-install profiler oracle configured for {scenario.lang} in X2."
            ),
        )


def _strip_timestamps(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_timestamps(v) for k, v in obj.items() if k != "generated_at"}
    if isinstance(obj, list):
        return [_strip_timestamps(v) for v in obj]
    return obj


@pytest.mark.proof
@pytest.mark.requirement("B16", "G8")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step16_17_reports_and_history(scenario: ScenarioState) -> None:
    rep = scenario.results.get("report_run")
    hruns = scenario.results["history_runs"]
    hregs = scenario.results["history_regressions"]
    assert rep is not None and rep.exit_code == 0, rep.combined if rep else "missing"
    r1_norm = _strip_timestamps(json.loads(scenario.report_run1))
    r2_norm = _strip_timestamps(json.loads(scenario.report_run2))
    assert r1_norm == r2_norm, "Report output was not deterministic (excluding generated_at)"
    assert hruns.exit_code == 0 and scenario.fast_run_id and scenario.fast_run_id in hruns.stdout
    regs = (hregs.data or {}).get("regressions", [])
    assert hregs.exit_code == 0 and isinstance(regs, list) and len(regs) >= 4, (
        f"Expected >= 4 persisted regression comparisons, got {len(regs)}"
    )


@pytest.mark.proof
@pytest.mark.requirement("B3", "B4", "B5")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_step15_native_adapter_status_check(scenario: ScenarioState) -> None:
    if scenario.lang == "javascript":
        native_dir = FIXTURES_ROOT / "javascript-native"
        res = run_caliper(
            [
                "--project",
                str(native_dir),
                "benchmark",
                "adapters",
                "--json",
            ],
            cwd=native_dir,
        )
        assert res.exit_code == 0 and "node-protocol" in res.stdout
    elif scenario.lang in ("python", "rust"):
        mark_not_applicable(
            f"Native framework fixture execution for {scenario.lang} runs in X2/X7 optional-tool"
            " matrix."
        )
    else:
        mark_not_applicable(f"No X1a/X1b B3-B5 requirement assigned to {scenario.lang}.")
