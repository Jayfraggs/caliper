"""`caliper skill` installer CLI: list, install, status, uninstall (G3)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal

import typer
import yaml

from caliper import __version__
from caliper.cli.support import CLI_JSON_SCHEMA, emit_json, get_ctx
from caliper.models import ExitCode
from caliper.utils import utc_now, utc_now_iso

skill_app = typer.Typer(
    name="skill",
    help="List, install, inspect, and uninstall the bundled Caliper Agent Skill.",
    no_args_is_help=True,
)

MARKER_FILE = ".caliper-installed.json"


@dataclass(frozen=True)
class AgentTarget:
    name: str
    status: Literal["documented", "verified"]
    project_path: str
    user_path_posix: str
    user_path_windows: str
    adapter_doc: str
    checklist_doc: str
    ambiguous: bool = False
    ambiguous_candidates: tuple[str, ...] = ()
    notes: str = ""


# Grounded in skills/caliper/adapters/*.md and README.md; never guesses ambiguous targets.
SKILL_TARGETS: dict[str, AgentTarget] = {
    "claude-code": AgentTarget(
        name="claude-code",
        status="documented",
        project_path=".claude/skills",
        user_path_posix="~/.claude/skills",
        user_path_windows="%USERPROFILE%\\.claude\\skills",
        adapter_doc="skills/caliper/adapters/claude-code.md",
        checklist_doc="docs/verification/CHECKLIST-claude-code.md",
    ),
    "opencode": AgentTarget(
        name="opencode",
        status="documented",
        project_path=".opencode/skills",
        user_path_posix="~/.config/opencode/skills",
        user_path_windows="%USERPROFILE%\\.config\\opencode\\skills",
        adapter_doc="skills/caliper/adapters/opencode.md",
        checklist_doc="docs/verification/CHECKLIST-opencode.md",
    ),
    "codex": AgentTarget(
        name="codex",
        status="documented",
        project_path=".agents/skills",
        user_path_posix="~/.agents/skills",
        user_path_windows="%USERPROFILE%\\.agents\\skills",
        adapter_doc="skills/caliper/adapters/codex.md",
        checklist_doc="docs/verification/CHECKLIST-codex.md",
    ),
    "gemini-cli": AgentTarget(
        name="gemini-cli",
        status="documented",
        project_path=".gemini/skills",
        user_path_posix="~/.gemini/skills",
        user_path_windows="%USERPROFILE%\\.gemini\\skills",
        adapter_doc="skills/caliper/adapters/gemini-cli.md",
        checklist_doc="docs/verification/CHECKLIST-gemini-cli.md",
    ),
    "antigravity": AgentTarget(
        name="antigravity",
        status="documented",
        project_path=".agents/skills",
        user_path_posix="~/.gemini/config/skills",
        user_path_windows="%USERPROFILE%\\.gemini\\config\\skills",
        adapter_doc="skills/caliper/adapters/antigravity.md",
        checklist_doc="docs/verification/CHECKLIST-antigravity.md",
        ambiguous=True,
        ambiguous_candidates=(".agents/skills", ".agent/skills"),
        notes="Pass --path DIR explicitly until Antigravity path is live-verified.",
    ),
}


def find_packaged_skill() -> Path:
    """Locate bundled skill inside wheel (`caliper/_skill`) or repo checkout (`skills/caliper`)."""
    bundled = Path(__file__).resolve().parent.parent / "_skill"
    if (bundled / "SKILL.md").is_file():
        return bundled
    repo_copy = Path(__file__).resolve().parents[3] / "skills" / "caliper"
    if (repo_copy / "SKILL.md").is_file():
        return repo_copy
    raise FileNotFoundError("Bundled Caliper skill (SKILL.md) not found.")


def read_skill_metadata(skill_dir: Path) -> dict[str, Any]:
    """Read name, version, and toolkit_range from SKILL.md YAML frontmatter."""
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    if not text.startswith("---"):
        return {"name": "caliper", "version": "unknown", "toolkit_range": ""}
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {"name": "caliper", "version": "unknown", "toolkit_range": ""}
    fm = yaml.safe_load(parts[1]) or {}
    raw_meta = fm.get("metadata")
    meta: dict[str, Any] = raw_meta if isinstance(raw_meta, dict) else {}
    return {
        "name": str(fm.get("name", "caliper")),
        "version": str(meta.get("version", "unknown")),
        "toolkit_range": str(meta.get("toolkit_range", "")),
    }


def _sha256_tree(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name == MARKER_FILE:
            continue
        rel = p.relative_to(root).as_posix()
        hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def render_target_path(
    target: AgentTarget,
    scope: str,
    project_root: Path,
    *,
    is_windows: bool | None = None,
) -> str:
    """Render target directory path template for POSIX or Windows."""
    win = (os.name == "nt") if is_windows is None else is_windows
    if scope == "project":
        return str((project_root / target.project_path).resolve())
    if win:
        return target.user_path_windows
    return str(Path(target.user_path_posix).expanduser())


def _resolve_install_dir(
    agent: str | None,
    scope: str,
    custom_path: Path | None,
    project_root: Path,
) -> tuple[Path, AgentTarget | None]:
    if scope not in {"project", "user"}:
        raise ValueError(f"Invalid --scope {scope!r}; expected 'project' or 'user'.")
    if custom_path is not None:
        return custom_path.resolve() / "caliper", SKILL_TARGETS.get(agent or "")
    if agent is None or agent not in SKILL_TARGETS:
        known = ", ".join(sorted(SKILL_TARGETS))
        raise ValueError(f"Specify --agent ({known}) or --path DIR.")
    target = SKILL_TARGETS[agent]
    if target.ambiguous:
        cands = ", ".join(target.ambiguous_candidates)
        raise ValueError(
            f"Target {agent!r} has an ambiguous install path ({cands}; see {target.adapter_doc}). "
            "Refusing to guess; pass --path DIR explicitly."
        )
    base = Path(render_target_path(target, scope, project_root))
    return base / "caliper", target


@skill_app.command("list")
def skill_list_cmd(
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Show the bundled skill, version, compatibility, and known agent targets."""
    skill_dir = find_packaged_skill()
    meta = read_skill_metadata(skill_dir)
    targets = [
        {
            "name": t.name,
            "status": t.status,
            "ambiguous": t.ambiguous,
            "project_path": t.project_path,
            "user_path_posix": t.user_path_posix,
            "user_path_windows": t.user_path_windows,
            "adapter_doc": t.adapter_doc,
            "checklist_doc": t.checklist_doc,
        }
        for t in SKILL_TARGETS.values()
    ]
    if json_out:
        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "skill.list",
                "skill": meta,
                "toolkit_version": __version__,
                "source_dir": str(skill_dir),
                "targets": targets,
            }
        )
        return
    typer.echo(
        f"Skill: {meta['name']} v{meta['version']} "
        f"(toolkit={__version__}, range={meta['toolkit_range']})"
    )
    for t in SKILL_TARGETS.values():
        amb = " [AMBIGUOUS: pass --path]" if t.ambiguous else ""
        typer.echo(f"  - {t.name}: {t.status}{amb} ({t.project_path})")


@skill_app.command("install")
def skill_install_cmd(
    ctx: typer.Context,
    agent: Annotated[str | None, typer.Option("--agent", help="Target agent name.")] = None,
    scope: Annotated[
        str,
        typer.Option("--scope", help="Install scope: project or user."),
    ] = "project",
    path: Annotated[
        Path | None, typer.Option("--path", help="Explicit parent directory for caliper/.")
    ] = None,
    link: Annotated[
        bool, typer.Option("--link", help="Symlink instead of copy (falls back to copy).")
    ] = False,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show planned action without writing.")
    ] = False,
    force: Annotated[
        bool, typer.Option("--force", help="Back up and overwrite an existing caliper/ folder.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Copy or symlink the bundled Caliper skill into an agent's skills directory."""
    state = get_ctx(ctx)
    try:
        dest, target = _resolve_install_dir(agent, scope, path, state.project_root)
    except ValueError as exc:
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    src = find_packaged_skill()
    meta = read_skill_metadata(src)
    if dest.exists() and not force:
        msg = f"Destination already exists: {dest}. Pass --force to back up and replace."
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG))

    method = "symlink" if link else "copy"
    if dry_run:
        if json_out:
            emit_json(
                {
                    "schema": CLI_JSON_SCHEMA,
                    "command": "skill.install",
                    "dry_run": True,
                    "destination": str(dest),
                    "method": method,
                    "skill": meta,
                }
            )
            return
        typer.echo(f"[dry-run] Would {method} {src} -> {dest}")
        return

    backup_path: Path | None = None
    if dest.exists() or dest.is_symlink():
        stamp = utc_now().strftime("%Y%m%dT%H%M%SZ")
        backup_path = dest.with_name(f"caliper.backup-{stamp}")
        dest.rename(backup_path)

    dest.parent.mkdir(parents=True, exist_ok=True)
    warning: str | None = None
    if link:
        try:
            dest.symlink_to(src, target_is_directory=True)
        except OSError as exc:
            warning = f"Symlink failed ({exc}); fell back to copy."
            method = "copy"
            shutil.copytree(src, dest)
    else:
        shutil.copytree(src, dest)

    marker: dict[str, Any] = {
        "schema_version": "1.0",
        "toolkit_version": __version__,
        "skill_name": meta["name"],
        "skill_version": meta["version"],
        "installed_at": utc_now_iso(),
        "source": str(src),
        "method": method,
        "files": _sha256_tree(dest),
    }
    if method == "copy":
        (dest / MARKER_FILE).write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")

    status_label = target.status if target else "documented"
    checklist = target.checklist_doc if target else "docs/verification/CHECKLIST-portable-agents.md"
    if json_out:
        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "skill.install",
                "destination": str(dest),
                "method": method,
                "backup": str(backup_path) if backup_path else None,
                "warning": warning,
                "adapter_status": status_label,
                "checklist": checklist,
                "skill": meta,
            }
        )
        return
    if warning:
        typer.echo(f"Warning: {warning}", err=True)
    typer.echo(f"Installed {meta['name']} v{meta['version']} to {dest} ({method}).")
    if backup_path:
        typer.echo(f"Backed up previous directory to {backup_path}.")
    typer.echo(f"Adapter status: {status_label} (verify with {checklist}).")


@skill_app.command("status")
def skill_status_cmd(
    ctx: typer.Context,
    agent: Annotated[str | None, typer.Option("--agent", help="Target agent name.")] = None,
    scope: Annotated[
        str,
        typer.Option("--scope", help="Install scope: project or user."),
    ] = "project",
    path: Annotated[
        Path | None, typer.Option("--path", help="Explicit parent directory for caliper/.")
    ] = None,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Compare an installed skill directory against the bundled skill (read-only)."""
    state = get_ctx(ctx)
    try:
        dest, _ = _resolve_install_dir(agent, scope, path, state.project_root)
    except ValueError as exc:
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    if not dest.exists():
        result = {"installed": False, "destination": str(dest), "state": "not_installed"}
    elif dest.is_symlink():
        result = {"installed": True, "destination": str(dest), "state": "symlink"}
    else:
        bundled_hashes = _sha256_tree(find_packaged_skill())
        inst_hashes = _sha256_tree(dest)
        marker_path = dest / MARKER_FILE
        marker_ver = None
        if marker_path.is_file():
            marker_ver = json.loads(marker_path.read_text(encoding="utf-8")).get("skill_version")
        state_str = "clean" if inst_hashes == bundled_hashes else "modified_or_outdated"
        result = {
            "installed": True,
            "destination": str(dest),
            "state": state_str,
            "installed_version": marker_ver,
            "bundled_version": read_skill_metadata(find_packaged_skill())["version"],
            "has_marker": marker_path.is_file(),
        }
    if json_out:
        emit_json({"schema": CLI_JSON_SCHEMA, "command": "skill.status", **result})
        return
    typer.echo(f"{dest}: {result['state']}")


@skill_app.command("uninstall")
def skill_uninstall_cmd(
    ctx: typer.Context,
    agent: Annotated[str | None, typer.Option("--agent", help="Target agent name.")] = None,
    scope: Annotated[
        str,
        typer.Option("--scope", help="Install scope: project or user."),
    ] = "project",
    path: Annotated[
        Path | None, typer.Option("--path", help="Explicit parent directory for caliper/.")
    ] = None,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Show planned removal without deleting.")
    ] = False,
    json_out: Annotated[bool, typer.Option("--json", help="Emit JSON output.")] = False,
) -> None:
    """Remove a marker-verified Caliper skill installation (never deletes unknown dirs)."""
    state = get_ctx(ctx)
    try:
        dest, _ = _resolve_install_dir(agent, scope, path, state.project_root)
    except ValueError as exc:
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": str(exc)})
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=int(ExitCode.INVALID_ARGS_OR_CONFIG)) from exc

    if not dest.exists() and not dest.is_symlink():
        msg = f"Nothing installed at {dest}."
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.GENERAL_FAILURE))

    if dest.is_symlink():
        if not dry_run:
            dest.unlink()
        if json_out:
            emit_json(
                {
                    "schema": CLI_JSON_SCHEMA,
                    "command": "skill.uninstall",
                    "removed": str(dest),
                    "dry_run": dry_run,
                }
            )
            return
        typer.echo(f"{'[dry-run] Would remove' if dry_run else 'Removed'} symlink {dest}.")
        return

    marker_path = dest / MARKER_FILE
    if not marker_path.is_file():
        msg = f"Refusing to remove {dest}: missing {MARKER_FILE} marker."
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED))

    marker = json.loads(marker_path.read_text(encoding="utf-8"))
    if _sha256_tree(dest) != marker.get("files", {}):
        msg = f"Refusing to remove {dest}: files were modified after installation."
        if json_out:
            emit_json({"schema": CLI_JSON_SCHEMA, "ok": False, "error": msg})
        else:
            typer.echo(msg, err=True)
        raise typer.Exit(code=int(ExitCode.SAFETY_BLOCKED))

    if not dry_run:
        shutil.rmtree(dest)
    if json_out:
        emit_json(
            {
                "schema": CLI_JSON_SCHEMA,
                "command": "skill.uninstall",
                "removed": str(dest),
                "dry_run": dry_run,
            }
        )
        return
    typer.echo(f"{'[dry-run] Would remove' if dry_run else 'Removed'} {dest}.")
