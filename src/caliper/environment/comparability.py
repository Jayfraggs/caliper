"""Immutable environment records and comparability classifier (L4, T5)."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from caliper.environment.git_info import inspect_git
from caliper.environment.hardware import capture_full_environment

HARD_FIELDS = (
    "os_name",
    "architecture",
    "cpu_model",
    "logical_cores",
    "physical_cores",
    "total_ram_bytes",
    "runtimes",
    "tool_versions",
)
SOFT_FIELDS = (
    "os_release",
    "git_commit",
    "git_dirty",
    "load_average",
    "selected_env_vars",
    "power_thermal_state",
)


class EnvironmentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    id: str
    os_name: str
    os_release: str | None = None
    architecture: str | None = None
    cpu_model: str | None = None
    logical_cores: int | None = None
    physical_cores: int | None = None
    total_ram_bytes: int | None = None
    runtimes: dict[str, str | None] = Field(default_factory=dict)
    tool_versions: dict[str, str] = Field(default_factory=dict)
    git_commit: str | None = None
    git_dirty: bool | None = None
    selected_env_vars: dict[str, str] = Field(default_factory=dict)
    load_average: tuple[float, float, float] | None = None
    power_thermal_state: str | None = None


class FieldDifference(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str
    kind: Literal["hard", "soft", "unknown"]
    left: Any
    right: Any


class EnvironmentComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["identical", "compatible", "different", "unknown"]
    hard_differences: list[FieldDifference] = Field(default_factory=list)
    soft_differences: list[FieldDifference] = Field(default_factory=list)
    unknown_fields: list[str] = Field(default_factory=list)


def capture_environment_record(
    project_root: Path,
    *,
    extra_env_vars: Sequence[str] = (),
    tool_versions: dict[str, str] | None = None,
) -> EnvironmentRecord:
    """Capture an immutable environment record with content-hashed stable ID."""
    full = capture_full_environment(project_root)
    git_info = inspect_git(project_root)
    selected_env = {k: os.environ[k] for k in sorted(extra_env_vars) if k in os.environ}

    load_avg: tuple[float, float, float] | None = None
    if hasattr(os, "getloadavg"):
        try:
            l1, l5, l15 = os.getloadavg()
            load_avg = (round(l1, 3), round(l5, 3), round(l15, 3))
        except OSError:
            load_avg = None

    core_payload = {
        "os_name": full["os_name"],
        "os_release": full["os_release"],
        "architecture": full["architecture"],
        "cpu_model": full["cpu_model"],
        "logical_cores": full["logical_cores"],
        "physical_cores": full["physical_cores"],
        "total_ram_bytes": full["total_ram_bytes"],
        "runtimes": full["runtimes"],
        "tool_versions": dict(tool_versions or {}),
        "git_commit": git_info.get("head_commit"),
        "git_dirty": git_info.get("dirty"),
        "selected_env_vars": selected_env,
        "load_average": load_avg,
        "power_thermal_state": full["power_thermal_state"],
    }
    digest = hashlib.sha256(
        json.dumps(core_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()[:12]

    return EnvironmentRecord(id=f"env-{digest}", **core_payload)


def compare_environments(a: EnvironmentRecord, b: EnvironmentRecord) -> EnvironmentComparison:
    """Classify comparability between two environment records."""
    hard_diffs: list[FieldDifference] = []
    soft_diffs: list[FieldDifference] = []
    unknown: list[str] = []

    for f in HARD_FIELDS:
        va = getattr(a, f)
        vb = getattr(b, f)
        if va is None or vb is None:
            if va != vb:
                hard_diffs.append(FieldDifference(field=f, kind="hard", left=va, right=vb))
            else:
                unknown.append(f)
        elif va != vb:
            hard_diffs.append(FieldDifference(field=f, kind="hard", left=va, right=vb))

    for f in SOFT_FIELDS:
        va = getattr(a, f)
        vb = getattr(b, f)
        if va != vb:
            soft_diffs.append(FieldDifference(field=f, kind="soft", left=va, right=vb))

    if a.id == b.id and not hard_diffs and not soft_diffs:
        status: Literal["identical", "compatible", "different", "unknown"] = "identical"
    elif hard_diffs:
        status = "different"
    elif unknown and not soft_diffs:
        status = "unknown"
    elif soft_diffs:
        status = "compatible"
    else:
        status = "identical"

    return EnvironmentComparison(
        status=status,
        hard_differences=hard_diffs,
        soft_differences=soft_diffs,
        unknown_fields=unknown,
    )
