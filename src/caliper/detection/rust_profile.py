"""Static Rust Cargo.toml / toolchain build-profile inspection helper (L4)."""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any


def inspect_rust_build_profile(
    project_root: Path,
    *,
    active_profile: str = "release",
) -> dict[str, Any]:
    """Read Cargo.toml and rust-toolchain statically without executing cargo or editing files."""
    cargo_toml = project_root / "Cargo.toml"
    data: dict[str, Any] = {}
    if cargo_toml.is_file():
        try:
            data = tomllib.loads(cargo_toml.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError):
            data = {}

    profiles = data.get("profile", {})
    prof_cfg: dict[str, Any] = {}
    if isinstance(profiles, dict):
        raw_prof = profiles.get(active_profile)
        if isinstance(raw_prof, dict):
            prof_cfg = raw_prof

    default_opt: int | str = 0 if active_profile == "dev" else 3
    opt_level = prof_cfg.get("opt-level", default_opt)
    debug = prof_cfg.get("debug", active_profile == "dev")
    lto = prof_cfg.get("lto", False)
    codegen_units = prof_cfg.get("codegen-units")
    panic_strategy = prof_cfg.get("panic")

    toolchain: str | None = None
    rt_toml = project_root / "rust-toolchain.toml"
    rt_plain = project_root / "rust-toolchain"
    if rt_toml.is_file():
        try:
            rt_data = tomllib.loads(rt_toml.read_text(encoding="utf-8"))
            tc_section = rt_data.get("toolchain", {})
            if isinstance(tc_section, dict) and tc_section.get("channel"):
                toolchain = str(tc_section["channel"])
        except (OSError, tomllib.TOMLDecodeError):
            pass
    elif rt_plain.is_file():
        toolchain = rt_plain.read_text(encoding="utf-8").strip() or None

    dev_deps = data.get("dev-dependencies", {})
    deps = data.get("dependencies", {})
    all_deps = set(dev_deps.keys() if isinstance(dev_deps, dict) else ()) | set(
        deps.keys() if isinstance(deps, dict) else ()
    )

    benches_raw = data.get("bench", [])
    custom_benches: list[str] = []
    if isinstance(benches_raw, list):
        for b in benches_raw:
            if isinstance(b, dict) and b.get("harness") is False and b.get("name"):
                custom_benches.append(str(b["name"]))

    blocking_flags: list[str] = []
    warnings: list[str] = []

    if active_profile == "dev" or str(opt_level) == "0":
        blocking_flags.append("unoptimised_profile")
        warnings.append(
            f"BLOCKING: Rust profile '{active_profile}' is unoptimised (opt-level={opt_level}); "
            "run benchmarks with `--release` or `bench` profile."
        )
    if active_profile in {"release", "bench"} and debug in (False, 0, "0", "none"):
        warnings.append(
            f"WARNING: Rust profile '{active_profile}' lacks debug symbols (debug={debug!r}). "
            'Advice: set `debug = true` or `debug = "line-tables-only"` under '
            f"`[profile.{active_profile}]` for readable profiler stacks."
        )

    workspace = data.get("workspace", {})
    members = workspace.get("members", []) if isinstance(workspace, dict) else []

    return {
        "active_profile": active_profile,
        "opt_level": opt_level,
        "lto": lto,
        "codegen_units": codegen_units,
        "debug": debug,
        "panic": panic_strategy,
        "toolchain": toolchain,
        "has_criterion": "criterion" in all_deps,
        "has_divan": "divan" in all_deps,
        "custom_benches": custom_benches,
        "workspace_members": [str(m) for m in members] if isinstance(members, list) else [],
        "blocking_flags": blocking_flags,
        "warnings": warnings,
    }
