"""Materialize OS-sensitive edge traps (symlinks, deep tree, many files) into a temp copy."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def materialize_monorepo_with_dynamic_traps(
    source_monorepo: Path,
    dest_dir: Path,
    *,
    deep_depth: int = 40,
    many_files_count: int = 1200,
) -> dict[str, str]:
    """Copy `source_monorepo` to `dest_dir` and add dynamic traps safely (skips symlinks if denied)."""
    shutil.copytree(source_monorepo, dest_dir, dirs_exist_ok=True)
    info: dict[str, str] = {"symlinks": "created"}

    # Very deep nested directory tree
    deep = dest_dir / "traps" / "deep"
    for idx in range(deep_depth):
        deep = deep / f"d{idx:02d}"
    deep.mkdir(parents=True, exist_ok=True)
    (deep / "leaf.txt").write_text("deep leaf\n", encoding="utf-8")

    # Many files directory (triggers file-scan caps)
    many = dest_dir / "traps" / "many-files"
    many.mkdir(parents=True, exist_ok=True)
    for idx in range(many_files_count):
        (many / f"f{idx:04d}.txt").write_text("x\n", encoding="utf-8")

    # Symlink loop & symlink outside tree (may require Developer Mode on Windows)
    outside = dest_dir.parent / "outside-secret.txt"
    outside.write_text("OUTSIDE_MARKER\n", encoding="utf-8")
    loop_dir = dest_dir / "traps" / "symlink-loop"
    loop_dir.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(loop_dir, loop_dir / "self")
        os.symlink(outside, loop_dir / "outside-link.txt")
    except (OSError, NotImplementedError) as exc:
        info["symlinks"] = f"unsupported: {exc}"
    return info
