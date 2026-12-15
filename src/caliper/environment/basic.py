"""Minimal environment capture (L3, P1)."""

from __future__ import annotations

import os
import platform
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from caliper.execution import find_executable


class EnvironmentSnapshot(BaseModel):
    """Basic platform and runtime facts; missing values are None with reasons."""

    model_config = ConfigDict(extra="forbid")

    os_name: str
    os_release: str | None = None
    architecture: str | None = None
    python_version: str
    python_implementation: str
    cpu_count: int | None = None
    in_container: bool
    in_ci: bool
    git_available: bool
    git_path: str | None = None
    missing_reasons: dict[str, str] = Field(default_factory=dict)


def normalize_os_name(system: str | None = None) -> str:
    raw = (system or platform.system()).strip().lower()
    if raw == "darwin":
        return "macos"
    if raw in {"linux", "windows"}:
        return raw
    return raw or "unknown"


def _detect_container() -> bool:
    if Path("/.dockerenv").exists() or Path("/run/.containerenv").exists():
        return True
    cgroup = Path("/proc/1/cgroup")
    if cgroup.is_file():
        try:
            text = cgroup.read_text(encoding="utf-8", errors="ignore")
            if any(tok in text for tok in ("docker", "kubepods", "containerd", "lxc")):
                return True
        except OSError:
            pass
    return False


def _detect_ci() -> bool:
    return any(
        os.environ.get(var)
        for var in ("CI", "GITHUB_ACTIONS", "GITLAB_CI", "BUILDKITE", "CIRCLECI")
    )


def capture_environment() -> EnvironmentSnapshot:
    missing: dict[str, str] = {}

    rel = platform.release().strip() or None
    if rel is None:
        missing["os_release"] = "platform.release() returned empty string"

    arch = platform.machine().strip() or None
    if arch is None:
        missing["architecture"] = "platform.machine() returned empty string"

    cpus = os.cpu_count()
    if cpus is None:
        missing["cpu_count"] = "os.cpu_count() returned None"

    git_exe = find_executable("git")
    if git_exe is None:
        missing["git_path"] = "git executable not found on PATH"

    return EnvironmentSnapshot(
        os_name=normalize_os_name(),
        os_release=rel,
        architecture=arch,
        python_version=platform.python_version(),
        python_implementation=platform.python_implementation(),
        cpu_count=cpus,
        in_container=_detect_container(),
        in_ci=_detect_ci(),
        git_available=git_exe is not None,
        git_path=str(git_exe) if git_exe is not None else None,
        missing_reasons=missing,
    )


def build_minimal_project_record(
    project_id: str,
    project_root: Path,
    name: str,
    env: EnvironmentSnapshot,
    *,
    created_at_iso: str,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "id": project_id,
        "project_id": project_id,
        "name": project_root.name if name == "auto" else name,
        "root": str(project_root),
        "platform": env.os_name,
        "created_at": created_at_iso,
        "source": "caliper.init",
    }
