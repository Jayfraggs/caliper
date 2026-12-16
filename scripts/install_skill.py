#!/usr/bin/env python3
"""Cross-platform installer for the `skills/caliper` skill bundle (stdlib only)."""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path


def install_skill(
    dest: Path,
    *,
    source: Path | None = None,
    link: bool = False,
    force: bool = False,
) -> Path:
    """Copy or symlink `skills/caliper` to `dest`."""
    repo_root = Path(__file__).resolve().parent.parent
    src = (source or (repo_root / "skills" / "caliper")).resolve()
    if not (src / "SKILL.md").is_file():
        raise FileNotFoundError(f"Skill source not found at {src}")

    target = dest.expanduser().resolve()
    if target.exists() or target.is_symlink():
        if not force:
            raise FileExistsError(
                f"Destination already exists: {target}. Pass --force to replace."
            )
        if target.is_symlink() or target.is_file():
            target.unlink()
        else:
            shutil.rmtree(target)

    target.parent.mkdir(parents=True, exist_ok=True)
    if link:
        os.symlink(src, target, target_is_directory=True)
        print(f"Symlinked {src} -> {target}")
    else:
        shutil.copytree(src, target)
        print(f"Copied {src} -> {target}")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install the Caliper skill folder.")
    parser.add_argument("destination", type=Path, help="Target skill directory (e.g. .agents/skills/caliper).")
    parser.add_argument("--link", action="store_true", help="Create a symlink instead of copying.")
    parser.add_argument("--force", action="store_true", help="Overwrite destination if it exists.")
    args = parser.parse_args(argv)
    try:
        install_skill(args.destination, link=args.link, force=args.force)
    except (FileExistsError, FileNotFoundError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
