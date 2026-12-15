"""Diagnostic checks for `caliper doctor` (L3)."""

from __future__ import annotations

import importlib.metadata
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from caliper.config import ConfigError, load_config
from caliper.environment.basic import EnvironmentSnapshot, capture_environment
from caliper.execution import find_executable
from caliper.integrations import CapabilityRegistry
from caliper.models import CapabilityResult, CapabilityStatus
from caliper.storage import FileLock, LockTimeoutError

MIN_DEPS: dict[str, tuple[int, ...]] = {
    "typer": (0, 12, 5),
    "pydantic": (2, 5, 3),
    "pyyaml": (6, 0, 1),
}


def _parse_ver_tuple(ver_str: str) -> tuple[int, ...]:
    nums: list[int] = []
    for part in ver_str.split("."):
        digits = "".join(ch for ch in part if ch.isdigit())
        if not digits:
            break
        nums.append(int(digits))
    return tuple(nums)


@dataclass(frozen=True)
class DoctorCheck:
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class DoctorReport:
    ok: bool
    environment: EnvironmentSnapshot
    checks: list[DoctorCheck]
    capabilities: list[CapabilityResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "environment": self.environment.model_dump(mode="json"),
            "checks": [{"name": c.name, "ok": c.ok, "detail": c.detail} for c in self.checks],
            "capabilities": [cap.model_dump(mode="json") for cap in self.capabilities],
        }


def default_capability_registry() -> CapabilityRegistry:
    registry = CapabilityRegistry()

    def _probe_git() -> CapabilityResult:
        exe = find_executable("git")
        if exe is None:
            return CapabilityResult(
                name="git",
                category="vcs",
                status=CapabilityStatus.UNAVAILABLE,
                reason="git executable not found on PATH",
            )
        return CapabilityResult(
            name="git",
            category="vcs",
            status=CapabilityStatus.AVAILABLE,
            reason=f"Found at {exe}",
        )

    registry.register("git", _probe_git)
    return registry


def run_doctor(
    project_root: Path,
    *,
    registry: CapabilityRegistry | None = None,
) -> DoctorReport:
    env = capture_environment()
    checks: list[DoctorCheck] = []

    py_ok = sys.version_info >= (3, 11)
    checks.append(
        DoctorCheck(
            name="python_version",
            ok=py_ok,
            detail=f"{env.python_version} ({'supported' if py_ok else 'requires >=3.11'})",
        )
    )

    for pkg, min_ver in MIN_DEPS.items():
        try:
            installed = importlib.metadata.version(pkg)
            ok = _parse_ver_tuple(installed) >= min_ver
            min_str = ".".join(str(x) for x in min_ver)
            checks.append(
                DoctorCheck(
                    name=f"dep_{pkg}",
                    ok=ok,
                    detail=f"{installed} (minimum {min_str})",
                )
            )
        except importlib.metadata.PackageNotFoundError:
            checks.append(DoctorCheck(name=f"dep_{pkg}", ok=False, detail="not installed"))

    writable = os.access(project_root, os.W_OK) if project_root.exists() else False
    checks.append(
        DoctorCheck(
            name="project_writable",
            ok=writable,
            detail=f"{project_root} is {'writable' if writable else 'not writable'}",
        )
    )

    # Temp dir atomic write/replace check
    try:
        with tempfile.TemporaryDirectory(prefix="caliper-doc-") as tmp_dir:
            tmp_root = Path(tmp_dir)
            src = tmp_root / "a.tmp"
            dst = tmp_root / "b.json"
            src.write_text("ok\n", encoding="utf-8")
            os.replace(src, dst)
            lock_ok = True
            try:
                with FileLock(tmp_root / "test.lock", timeout_seconds=1.0):
                    pass
            except LockTimeoutError:
                lock_ok = False
        checks.append(DoctorCheck(name="temp_dir", ok=True, detail="atomic replace ok"))
        checks.append(
            DoctorCheck(
                name="file_lock",
                ok=lock_ok,
                detail="acquire/release ok" if lock_ok else "lock failed",
            )
        )
    except OSError as exc:
        checks.append(DoctorCheck(name="temp_dir", ok=False, detail=str(exc)))
        checks.append(DoctorCheck(name="file_lock", ok=False, detail="skipped"))

    path_val = os.environ.get("PATH", "")
    checks.append(
        DoctorCheck(
            name="path_env",
            ok=bool(path_val.strip()),
            detail="PATH is set" if path_val.strip() else "PATH is empty",
        )
    )

    checks.append(
        DoctorCheck(
            name="git",
            ok=True,
            detail=f"available at {env.git_path}" if env.git_available else "not found (optional)",
        )
    )

    cfg_path = project_root / ".caliper" / "config.yaml"
    if cfg_path.is_file():
        try:
            cfg = load_config(cfg_path)
            target = cfg.platform.target
            match = target == "auto" or target == env.os_name
            checks.append(
                DoctorCheck(
                    name="platform_target",
                    ok=match,
                    detail=f"configured={target}, detected={env.os_name}",
                )
            )
        except ConfigError as exc:
            checks.append(DoctorCheck(name="platform_target", ok=False, detail=str(exc)))

    reg = registry or default_capability_registry()
    capabilities = reg.check_all()
    overall_ok = all(c.ok for c in checks)
    return DoctorReport(
        ok=overall_ok,
        environment=env,
        checks=checks,
        capabilities=capabilities,
    )
