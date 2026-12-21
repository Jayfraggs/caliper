"""JavaScript/TypeScript package-manager and TS runner detection helpers (L1)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

_LOCKFILES: tuple[tuple[str, str], ...] = (
    ("bun.lock", "bun"),
    ("bun.lockb", "bun"),
    ("pnpm-lock.yaml", "pnpm"),
    ("yarn.lock", "yarn"),
    ("package-lock.json", "npm"),
)


def detect_js_package_manager(project_root: Path) -> tuple[str, str]:
    """Detect JS/TS package manager from `packageManager` field or lockfiles.

    Returns `(manager_name, evidence)`. Never installs anything.
    """
    pkg_json = project_root / "package.json"
    if pkg_json.is_file():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
        pm_field = data.get("packageManager")
        if isinstance(pm_field, str) and "@" in pm_field:
            name = pm_field.split("@", 1)[0].strip().lower()
            if name in {"npm", "pnpm", "yarn", "bun"}:
                return name, f"package.json packageManager={pm_field}"

    for lockfile, manager in _LOCKFILES:
        if (project_root / lockfile).is_file():
            return manager, f"lockfile:{lockfile}"

    return "npm", "default"


def _parse_node_major(node_version: str | None) -> int | None:
    if not node_version:
        return None
    m = re.match(r"^v?(\d+)", node_version.strip())
    return int(m.group(1)) if m else None


def detect_ts_runner(
    project_root: Path,
    *,
    node_version: str | None = None,
    has_project_script: bool = False,
) -> dict[str, Any]:
    """Recommend a TypeScript execution strategy in L1 priority order.

    Order: project script -> `tsx` -> `ts-node` -> Node >= 22 native stripping -> `tsc`.
    Never installs runners automatically.
    """
    if has_project_script:
        return {
            "status": "available",
            "runner": "project_script",
            "argv_prefix": [],
            "hint": "Use the project's declared package.json script.",
        }

    local_bin = project_root / "node_modules" / ".bin"
    for tool in ("tsx", "ts-node"):
        local_exe = local_bin / tool
        if local_exe.is_file():
            return {
                "status": "available",
                "runner": tool,
                "argv_prefix": [str(local_exe)],
                "hint": f"Found local {tool} in node_modules/.bin.",
            }
        sys_exe = shutil.which(tool)
        if sys_exe is not None:
            return {
                "status": "available",
                "runner": tool,
                "argv_prefix": [sys_exe],
                "hint": f"Found {tool} on PATH.",
            }

    major = _parse_node_major(node_version)
    if major is not None and major >= 22:
        return {
            "status": "available",
            "runner": "node-strip-types",
            "argv_prefix": ["node"],
            "hint": (
                f"Node {node_version} supports native TypeScript type stripping "
                "(type-only syntax; enums/namespaces require a bundler or tsx)."
            ),
        }

    tsc_local = local_bin / "tsc"
    if tsc_local.is_file() or shutil.which("tsc") is not None:
        return {
            "status": "available",
            "runner": "tsc",
            "argv_prefix": [],
            "hint": (
                "Compile TypeScript with `tsc` as a setup step, then run emitted JS with `node`."
            ),
        }

    return {
        "status": "missing_dependency",
        "runner": None,
        "argv_prefix": [],
        "hint": (
            "No TypeScript runner detected. Install `tsx` (recommended) or `ts-node`, "
            "upgrade to Node >= 22 for native type stripping, or compile with `tsc`."
        ),
    }
