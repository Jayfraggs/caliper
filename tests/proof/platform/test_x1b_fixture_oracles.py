"""X1b T4 oracle self-tests (no Caliper): Java, C#, C/C++ (Release + Debug variant)."""

from __future__ import annotations

import json
import os
import platform
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

from proof.fixtures import build_fixture, list_fixtures, load_fixture, resolve_argv
from proof.helpers import evidence

ROOT = Path(__file__).resolve().parents[3]
ORACLES_PATH = ROOT / "proof" / "oracles.yaml"
X1B_LANGS = ("java", "csharp", "cpp")


def _norm_os() -> str:
    sys_name = platform.system().lower()
    if sys_name.startswith("linux"):
        return "linux"
    if sys_name.startswith("win"):
        return "windows"
    if sys_name.startswith("darwin"):
        return "macos"
    return sys_name


def _fixture_map() -> dict[str, tuple[Path, dict[str, Any]]]:
    return {
        m["language"]: (d, m)
        for d, m in list_fixtures(kind="runnable", languages=list(X1B_LANGS))
        if not str(m["id"]).endswith("-debug")
    }


def _load_oracle(lang: str) -> dict[str, Any]:
    data = yaml.safe_load(ORACLES_PATH.read_text(encoding="utf-8"))
    plat = data["platforms"].get(_norm_os(), {})
    if plat.get("measured") and lang in plat.get("fixtures", {}):
        return dict(plat["fixtures"][lang])
    return {
        "spin_ms_fast": 500,
        "startup_overhead_ms": {"median": 150.0, "p95": 300.0, "p99": 400.0},
        "derived_fast_upper_ms": 500 + 400 + 125.0,
    }


def _kill_pid_safely(pid: int) -> None:
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
        else:
            os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


@pytest.fixture(autouse=True)
def _scope_to_language_cell(request: pytest.FixtureRequest) -> None:
    opt = str(request.config.getoption("--proof-language", default="none"))
    if opt not in ("python", "javascript", "typescript", "go", "rust", "java", "csharp", "cpp"):
        return
    if hasattr(request.node, "callspec") and "lang" in request.node.callspec.params:
        lang = str(request.node.callspec.params["lang"])
    else:
        lang = "cpp"
    if opt != lang:
        from proof.helpers import mark_not_applicable

        reason = f"Oracle self-test for {lang} is scoped to language={lang} cells"
        mark_not_applicable(reason, abort=True)


def _run_fixture(
    lang: str,
    env_extra: dict[str, str],
    *,
    timeout: float = 45.0,
) -> tuple[subprocess.CompletedProcess[str], float]:
    fdir, manifest = _fixture_map()[lang]
    build_fixture(fdir, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), fdir)
    env = dict(os.environ)
    env.update(env_extra)
    t0 = time.perf_counter_ns()
    proc = subprocess.run(argv, cwd=fdir, env=env, capture_output=True, text=True, timeout=timeout)
    elapsed_ms = (time.perf_counter_ns() - t0) / 1e6
    return proc, elapsed_ms


@pytest.mark.proof
@pytest.mark.requirement("B13")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_spin_within_oracle_tolerance(lang: str) -> None:
    oracle = _load_oracle(lang)
    spin_ms = int(oracle["spin_ms_fast"])
    upper_ms = float(oracle["derived_fast_upper_ms"])
    proc, elapsed_ms = _run_fixture(
        lang,
        {"CALIPER_PROOF_MODE": "spin", "CALIPER_PROOF_SPIN_MS": str(spin_ms)},
    )
    evidence(
        f"{lang}:spin:{spin_ms}",
        proc.returncode,
        f"elapsed_ms={elapsed_ms:.2f} upper={upper_ms:.2f}",
    )
    assert proc.returncode == 0, proc.stderr
    assert elapsed_ms >= spin_ms, f"{lang} spin finished early: {elapsed_ms:.2f}ms < {spin_ms}ms"
    assert elapsed_ms <= upper_ms, (
        f"{lang} spin exceeded oracle upper bound: {elapsed_ms:.2f}ms > {upper_ms:.2f}ms"
    )


@pytest.mark.proof
@pytest.mark.requirement("B6")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_counter_counts_exact_executions(lang: str, tmp_path: Path) -> None:
    counter = tmp_path / f"{lang}.counter"
    for _ in range(3):
        proc, _ = _run_fixture(
            lang,
            {"CALIPER_PROOF_MODE": "counter", "CALIPER_PROOF_COUNTER_FILE": str(counter)},
        )
        assert proc.returncode == 0, proc.stderr
    lines = [ln for ln in counter.read_text(encoding="utf-8").splitlines() if ln.strip()]
    evidence(f"{lang}:counter", 0, f"lines={len(lines)}")
    assert len(lines) == 3


@pytest.mark.proof
@pytest.mark.requirement("B11")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_fail_and_crash_after_n(lang: str, tmp_path: Path) -> None:
    fail_proc, _ = _run_fixture(lang, {"CALIPER_PROOF_MODE": "fail"})
    assert fail_proc.returncode == 1

    counter = tmp_path / f"{lang}-crash.counter"
    r1, _ = _run_fixture(
        lang,
        {
            "CALIPER_PROOF_MODE": "crash",
            "CALIPER_PROOF_SPIN_MS": "5",
            "CALIPER_PROOF_COUNTER_FILE": str(counter),
            "CALIPER_PROOF_CRASH_AFTER": "2",
        },
    )
    r2, _ = _run_fixture(
        lang,
        {
            "CALIPER_PROOF_MODE": "crash",
            "CALIPER_PROOF_SPIN_MS": "5",
            "CALIPER_PROOF_COUNTER_FILE": str(counter),
            "CALIPER_PROOF_CRASH_AFTER": "2",
        },
    )
    evidence(f"{lang}:crash", r2.returncode, f"attempt1={r1.returncode} attempt2={r2.returncode}")
    assert r1.returncode == 0
    assert r2.returncode != 0


@pytest.mark.proof
@pytest.mark.requirement("S9", "B11")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_hang_records_parent_and_grandchild_pids(lang: str, tmp_path: Path) -> None:
    fdir, manifest = _fixture_map()[lang]
    build_fixture(fdir, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), fdir)
    counter = tmp_path / f"{lang}-hang.counter"
    pids_file = Path(f"{counter}.pids")
    env = dict(os.environ)
    env["CALIPER_PROOF_MODE"] = "hang"
    env["CALIPER_PROOF_COUNTER_FILE"] = str(counter)
    proc = subprocess.Popen(
        argv, cwd=fdir, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    data: dict[str, int] = {}
    try:
        deadline = time.monotonic() + 15.0
        while time.monotonic() < deadline:
            if pids_file.is_file() and pids_file.read_text(encoding="utf-8").strip():
                data = json.loads(pids_file.read_text(encoding="utf-8"))
                break
            time.sleep(0.05)
        evidence(f"{lang}:hang", 0, json.dumps(data))
        assert data.get("parent_pid", 0) > 0
        assert data.get("grandchild_pid", 0) > 0
        assert data["parent_pid"] != data["grandchild_pid"]
    finally:
        if data.get("grandchild_pid"):
            _kill_pid_safely(int(data["grandchild_pid"]))
        _kill_pid_safely(proc.pid)
        proc.wait(timeout=5)


@pytest.mark.proof
@pytest.mark.requirement("P2")
@pytest.mark.os_scope("linux", "windows", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_hot_splits_cpu_80_20(lang: str) -> None:
    proc, _ = _run_fixture(lang, {"CALIPER_PROOF_MODE": "hot", "CALIPER_PROOF_SPIN_MS": "250"})
    assert proc.returncode == 0, proc.stderr
    timing = json.loads(proc.stdout.strip().splitlines()[-1])
    hot_ms = float(timing["hot_ms"])
    cold_ms = float(timing["cold_ms"])
    ratio = hot_ms / max(hot_ms + cold_ms, 1e-6)
    evidence(
        f"{lang}:hot",
        proc.returncode,
        f"hot_ms={hot_ms:.1f} cold_ms={cold_ms:.1f} frac={ratio:.3f}",
    )
    assert 0.65 <= ratio <= 0.92, f"{lang} hot fraction {ratio:.3f} outside [0.65, 0.92]"


@pytest.mark.proof
@pytest.mark.requirement("P3")
@pytest.mark.os_scope("linux", "macos")
@pytest.mark.parametrize("lang", X1B_LANGS)
def test_x1b_alloc_raises_peak_rss(lang: str) -> None:
    if sys.platform == "win32":
        from proof.helpers import mark_not_applicable

        mark_not_applicable(
            "POSIX resource.getrusage RUSAGE_CHILDREN peak RSS check runs on Linux/macOS."
        )
        return

    fdir, manifest = _fixture_map()[lang]
    build_fixture(fdir, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), fdir)
    env_base = dict(os.environ)
    env_base["CALIPER_PROOF_MODE"] = "alloc"
    env_base["CALIPER_PROOF_ALLOC_MB"] = "64"

    helper = (
        "import resource, subprocess, sys; "
        "subprocess.run(sys.argv[1:], check=True); "
        "print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)"
    )
    proc = subprocess.run(
        [sys.executable, "-c", helper, *argv],
        cwd=fdir,
        env=env_base,
        capture_output=True,
        text=True,
        timeout=45,
    )
    assert proc.returncode == 0, proc.stderr
    maxrss_raw = int(proc.stdout.strip().splitlines()[-1])
    peak_mb = (maxrss_raw / (1024 * 1024)) if sys.platform == "darwin" else (maxrss_raw / 1024.0)
    evidence(f"{lang}:alloc:64MB", proc.returncode, f"peak_rss_mb={peak_mb:.1f}")
    assert peak_mb >= 50.0, f"{lang} peak RSS {peak_mb:.1f} MiB did not reflect 64 MiB allocation"


@pytest.mark.proof
@pytest.mark.requirement("B13")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_cpp_debug_variant_builds_and_runs() -> None:
    fdir = ROOT / "fixtures" / "proof" / "cpp-debug"
    manifest = load_fixture(fdir)
    build_fixture(fdir, manifest)
    argv = resolve_argv(list(manifest["run"]["argv"]), fdir)
    env = dict(os.environ)
    env["CALIPER_PROOF_MODE"] = "spin"
    env["CALIPER_PROOF_SPIN_MS"] = "20"
    proc = subprocess.run(argv, cwd=fdir, env=env, capture_output=True, text=True, timeout=30)
    evidence("cpp-debug:spin:20", proc.returncode, proc.stderr[:200])
    assert proc.returncode == 0, proc.stderr
