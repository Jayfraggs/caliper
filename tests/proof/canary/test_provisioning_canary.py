"""Provisioning canary: proves OS, arch, Python, built-wheel identity, and tool versions."""

from __future__ import annotations

import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from proof.helpers import evidence, record_tool_versions
from proof.plan import DEFAULT_MATRIX, load_matrix

ROOT = Path(__file__).resolve().parents[3]


def _parse_version_tuple(raw: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", raw)
    return tuple(int(n) for n in nums[:3]) if nums else (0,)


def _version_at_least(observed: str, minimum: str) -> bool:
    obs = _parse_version_tuple(observed)
    req = _parse_version_tuple(minimum)
    width = max(len(obs), len(req))
    obs_p = obs + (0,) * (width - len(obs))
    req_p = req + (0,) * (width - len(req))
    return obs_p >= req_p


def _checkout_version() -> str | None:
    init_file = ROOT / "src" / "caliper" / "__init__.py"
    if not init_file.is_file():
        return None
    m = re.search(r'__version__\s*=\s*["\']([^"\']+)["\']', init_file.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def _norm_os() -> str:
    sys_name = platform.system().lower()
    if sys_name.startswith("linux"):
        return "linux"
    if sys_name.startswith("win"):
        return "windows"
    if sys_name.startswith("darwin"):
        return "macos"
    return sys_name


def _norm_arch() -> str:
    mach = platform.machine().lower()
    if mach in ("x86_64", "amd64", "x64"):
        return "x64"
    if mach in ("aarch64", "arm64"):
        return "arm64"
    return mach


@pytest.mark.proof
@pytest.mark.requirement("F10", "F13", "Q6")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_runner_os_arch_and_python(pytestconfig: pytest.Config) -> None:
    actual_os = _norm_os()
    actual_arch = _norm_arch()
    actual_py = f"{sys.version_info.major}.{sys.version_info.minor}"

    declared_os = pytestconfig.getoption("--proof-os")
    declared_arch = pytestconfig.getoption("--proof-arch")
    declared_py = pytestconfig.getoption("--proof-python")

    evidence(
        "platform.probe",
        0,
        f"os={actual_os} arch={actual_arch} python={actual_py}.{sys.version_info.micro}",
    )

    if declared_os:
        assert actual_os == declared_os, f"OS mismatch: actual={actual_os} declared={declared_os}"
    if declared_arch:
        assert actual_arch == declared_arch, (
            f"Arch mismatch: actual={actual_arch} declared={declared_arch}"
        )
    if declared_py:
        assert actual_py == declared_py, (
            f"Python mismatch: actual={actual_py} declared={declared_py}"
        )


@pytest.mark.proof
@pytest.mark.requirement("F2", "F3", "Q6")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_caliper_resolves_to_installed_wheel(pytestconfig: pytest.Config) -> None:
    import caliper

    caliper_path = Path(caliper.__file__).resolve()
    allow_editable = bool(pytestconfig.getoption("--proof-allow-editable"))
    src_tree = (ROOT / "src" / "caliper").resolve()

    if not allow_editable:
        in_site_packages = (
            "site-packages" in caliper_path.parts or "dist-packages" in caliper_path.parts
        )
        assert in_site_packages, (
            f"caliper imported from {caliper_path}, not site-packages/dist-packages"
        )
        assert not str(caliper_path).startswith(str(src_tree)), (
            f"caliper imported from source tree {src_tree}"
        )

    exe_name = "caliper.exe" if sys.platform == "win32" else "caliper"
    sibling = Path(sys.executable).parent / exe_name
    cli_exe = str(sibling) if sibling.is_file() else shutil.which("caliper")
    assert cli_exe is not None, (
        f"caliper console script not found next to {sys.executable} or on PATH"
    )
    proc = subprocess.run([cli_exe, "--version"], capture_output=True, text=True, timeout=30)
    out = (proc.stdout + proc.stderr).strip()
    evidence([cli_exe, "--version"], proc.returncode, out)
    assert proc.returncode == 0, f"caliper --version failed: {out}"

    expected = pytestconfig.getoption("--proof-expected-version") or _checkout_version()
    if expected:
        assert expected in out, f"Expected version {expected!r} in {out!r}"


@pytest.mark.proof
@pytest.mark.requirement("F10", "F16", "Q1", "Q2")
@pytest.mark.os_scope("linux", "windows", "macos")
def test_cell_tools_present_and_meet_minimum_versions(pytestconfig: pytest.Config) -> None:
    matrix_override = (
        Path(str(pytestconfig.getoption("--proof-matrix")))
        if (pytestconfig.getoption("--proof-matrix", default=None))
        else DEFAULT_MATRIX
    )
    matrix = load_matrix(matrix_override)

    lang = str(pytestconfig.getoption("--proof-language") or "python")
    if lang == "none":
        lang = "python"
    assert lang in matrix["languages"], f"Unknown language {lang!r} in matrix {matrix_override}"

    actual_os = _norm_os()
    cell_id = str(pytestconfig.getoption("--proof-cell") or "")
    runner_id = cell_id.split("--", 1)[0] if "--" in cell_id else ""

    lang_spec = matrix["languages"][lang]
    observed_versions: dict[str, str] = {}
    failures: list[str] = []

    for tool in lang_spec["tools"]:
        allowed_os = tool.get("os")
        if allowed_os and actual_os not in allowed_os:
            continue
        name = str(tool["name"])
        cmd = list(tool["command"])
        if name == "python" and cmd[0] == "python":
            cmd[0] = sys.executable
        exe = cmd[0] if Path(cmd[0]).is_file() else shutil.which(cmd[0])
        if not exe:
            failures.append(f"Missing required tool {name!r} ({cmd[0]!r}) for {lang}/{actual_os}")
            continue
        run_cmd = [exe, *cmd[1:]]
        try:
            proc = subprocess.run(run_cmd, capture_output=True, text=True, timeout=30)
        except OSError as exc:
            failures.append(f"Failed executing {name!r}: {exc}")
            continue
        combined = (proc.stdout + "\n" + proc.stderr).strip()
        evidence(run_cmd, proc.returncode, combined[:400])
        if proc.returncode != 0:
            failures.append(f"Tool {name!r} exited {proc.returncode}: {combined[:200]}")
            continue
        match = re.search(str(tool["version_regex"]), combined)
        if not match:
            failures.append(
                f"Could not parse version for {name!r} with {tool['version_regex']!r}: "
                f"{combined[:200]}"
            )
            continue
        found = match.group(1)
        observed_versions[name] = found
        if not _version_at_least(found, str(tool["min_version"])):
            failures.append(
                f"Tool {name!r} version {found} < required minimum {tool['min_version']}"
            )

    absent_notes: list[str] = []
    for entry in lang_spec.get("allowed_absent", []):
        if runner_id and runner_id not in entry["runners"]:
            continue
        tool_name = str(entry["tool"])
        found_path = shutil.which(tool_name)
        status = "present" if found_path else "absent"
        absent_notes.append(f"{tool_name}: {status} (allowed absent: {entry['reason']})")
    if absent_notes:
        evidence("allowed-absent-audit", 0, "\n".join(absent_notes))

    record_tool_versions(observed_versions)
    assert not failures, "Provisioning canary failed:\n- " + "\n- ".join(failures)
