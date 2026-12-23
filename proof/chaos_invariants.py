"""Invariant checks for X5 chaos and robustness tests (black-box, stdlib only)."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

from proof.cli_runner import run_caliper

DOCUMENTED_EXIT_CODES = frozenset(range(10))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def snapshot_protected_store(project: Path) -> dict[str, str]:
    """Snapshot SHA-256 hashes of baselines, run summaries, and existing history prefix."""
    cal = project / ".caliper"
    snap: dict[str, str] = {}
    if not cal.is_dir():
        return snap
    for sub in ("baselines", "benchmarks/summaries"):
        d = cal / sub
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.json")):
            if p.is_file():
                rel = p.relative_to(cal).as_posix()
                snap[rel] = _sha256(p)
    events = cal / "history" / "events.jsonl"
    if events.is_file():
        snap["__history_prefix__"] = _sha256(events)
        snap["__history_bytes__"] = str(events.stat().st_size)
    return snap


def is_pid_alive_zombie_aware(pid: int) -> bool:
    """Return True only if `pid` exists and is NOT a zombie process."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        code = ctypes.c_ulong(0)
        ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        ctypes.windll.kernel32.CloseHandle(handle)
        return bool(ok and code.value == 259)  # STILL_ACTIVE
    proc_stat = Path(f"/proc/{pid}/stat")
    if proc_stat.is_file():
        try:
            text = proc_stat.read_text(encoding="utf-8", errors="replace")
            rparen = text.rfind(")")
            if rparen != -1:
                fields = text[rparen + 2 :].split()
                if fields and fields[0] == "Z":
                    return False
        except OSError:
            return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def check_exit_code_documented(exit_code: int) -> list[str]:
    if exit_code not in DOCUMENTED_EXIT_CODES:
        return [f"undocumented exit code: {exit_code}"]
    return []


def check_no_traceback(text: str) -> list[str]:
    if "Traceback (most recent call last)" in text:
        return ["unhandled Python traceback detected in output"]
    return []


def check_protected_unchanged(project: Path, before: dict[str, str]) -> list[str]:
    """Assert previously stored baselines, summaries, and history prefix are byte-identical."""
    errors: list[str] = []
    cal = project / ".caliper"
    for key, expected_hash in before.items():
        if key in ("__history_prefix__", "__history_bytes__"):
            continue
        p = cal / key
        if not p.is_file():
            errors.append(f"protected record missing after fault: {key}")
        elif _sha256(p) != expected_hash:
            errors.append(f"protected record modified after fault: {key}")
    if "__history_prefix__" in before:
        events = cal / "history" / "events.jsonl"
        orig_len = int(before["__history_bytes__"])
        if not events.is_file():
            errors.append("history/events.jsonl missing after fault")
        else:
            raw = events.read_bytes()
            if len(raw) < orig_len:
                errors.append(f"history/events.jsonl shrunk ({len(raw)} < {orig_len})")
            else:
                prefix_hash = hashlib.sha256(raw[:orig_len]).hexdigest()
                if prefix_hash != before["__history_prefix__"]:
                    errors.append("history/events.jsonl existing prefix modified after fault")
    return errors


def check_no_false_completed_runs(project: Path) -> list[str]:
    """Assert no run claims `completed` with missing raw metrics or fewer samples than planned."""
    errors: list[str] = []
    summ_dir = project / ".caliper" / "benchmarks" / "summaries"
    if not summ_dir.is_dir():
        return errors
    for p in sorted(summ_dir.glob("*.json")):
        try:
            data: dict[str, Any] = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if data.get("status") != "completed":
            continue
        summaries = data.get("summaries") or {}
        if not summaries:
            errors.append(f"{p.name}: status=completed with empty summaries")
            continue
        plan = (data.get("sampling_plan") or {}).get("measurement_iterations") or {}
        planned = plan.get("value")
        if isinstance(planned, int) and planned > 0:
            for mname, msum in summaries.items():
                count = msum.get("count") if isinstance(msum, dict) else None
                if isinstance(count, int) and count < planned:
                    errors.append(
                        f"{p.name}: status=completed but {mname} count={count} < planned={planned}"
                    )
    return errors


def check_validate_clean_or_documented(project: Path, *, timeout: float = 30.0) -> list[str]:
    """Run `caliper validate --json` and assert documented exit code and no traceback."""
    r = run_caliper(["--project", str(project), "validate", "--json"], cwd=project, timeout=timeout)
    errors: list[str] = []
    errors.extend(check_exit_code_documented(r.exit_code))
    errors.extend(check_no_traceback(r.combined))
    if r.exit_code not in (0, 2, 5):
        errors.append(f"validate returned unexpected exit {r.exit_code}: {r.combined[:200]}")
    return errors


def check_all_invariants(
    project: Path,
    before_snapshot: dict[str, str],
    *,
    last_exit_code: int | None = None,
    last_output: str = "",
    pids: list[int] | None = None,
) -> list[str]:
    """Run all 5 X5 invariants and return a list of violation descriptions (empty = PASS)."""
    violations: list[str] = []
    if last_exit_code is not None:
        violations.extend(check_exit_code_documented(last_exit_code))
    if last_output:
        violations.extend(check_no_traceback(last_output))
    violations.extend(check_protected_unchanged(project, before_snapshot))
    violations.extend(check_no_false_completed_runs(project))
    for pid in pids or []:
        if is_pid_alive_zombie_aware(pid):
            violations.append(f"orphan process still alive after fault: pid={pid}")
    violations.extend(check_validate_clean_or_documented(project))
    return violations
