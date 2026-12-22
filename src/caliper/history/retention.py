"""Explicit, policy-gated retention and pruning for non-authoritative artifacts (L8, D-21)."""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from caliper.config import SafetyConfig, StorageRetentionConfig
from caliper.safety import ActionKind, SafetyAction, SafetyPolicy
from caliper.storage import JsonStorage
from caliper.utils import utc_now_iso

ALLOWED_PRUNE_CATEGORIES = frozenset({"raw_data", "reports", "profiles", "cache"})
PROTECTED_CATEGORIES = frozenset({"baselines", "experiments", "history"})


@dataclass(frozen=True)
class PruneCandidate:
    """A single file or directory eligible for explicit retention pruning."""

    path: Path
    category: str
    size_bytes: int
    age_days: float
    reason: str


def _dir_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def _protected_benchmark_ids(storage: JsonStorage) -> set[str]:
    """Collect benchmark IDs referenced by any baseline or experiment (never pruned)."""
    protected: set[str] = set()
    base_root = storage.root / "baselines"
    if base_root.is_dir():
        for p in base_root.rglob("base-*.json"):
            data = storage.read_json(p)
            bid = data.get("benchmark_id")
            if isinstance(bid, str):
                protected.add(bid)

    exp_root = storage.root / "experiments"
    if exp_root.is_dir():
        for p in exp_root.glob("exp-*.json"):
            data = storage.read_json(p)
            for key in ("baseline_benchmark_id", "candidate_benchmark_id"):
                bid = data.get(key)
                if isinstance(bid, str):
                    protected.add(bid)
    return protected


def plan_prune(
    storage: JsonStorage,
    retention: StorageRetentionConfig,
    *,
    categories: Sequence[str] | None = None,
    now: datetime | None = None,
) -> list[PruneCandidate]:
    """Identify prune candidates strictly within allowed categories."""
    selected = list(categories) if categories is not None else sorted(ALLOWED_PRUNE_CATEGORIES)
    for cat in selected:
        if cat in PROTECTED_CATEGORIES or cat not in ALLOWED_PRUNE_CATEGORIES:
            raise ValueError(
                f"Category '{cat}' cannot be pruned. Allowed: {sorted(ALLOWED_PRUNE_CATEGORIES)}; "
                f"protected: {sorted(PROTECTED_CATEGORIES)}."
            )

    ref_now = now or datetime.now(UTC)
    protected_runs = _protected_benchmark_ids(storage)
    candidates: list[PruneCandidate] = []

    if "raw_data" in selected:
        raw_root = storage.root / "benchmarks" / "raw"
        if raw_root.is_dir():
            for run_dir in sorted(raw_root.iterdir()):
                if not run_dir.is_dir() or run_dir.name in protected_runs:
                    continue
                mtime = datetime.fromtimestamp(run_dir.stat().st_mtime, tz=UTC)
                age = (ref_now - mtime).total_seconds() / 86400.0
                if age >= retention.raw_data_days:
                    candidates.append(
                        PruneCandidate(
                            path=run_dir,
                            category="raw_data",
                            size_bytes=_dir_size(run_dir),
                            age_days=round(age, 2),
                            reason=f"unreferenced raw_data older than {retention.raw_data_days}d",
                        )
                    )

    if "reports" in selected:
        rep_root = storage.root / "reports"
        if rep_root.is_dir():
            for p in sorted(rep_root.iterdir()):
                if p.name == "index.json":
                    continue
                mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=UTC)
                age = (ref_now - mtime).total_seconds() / 86400.0
                if age >= retention.reports_days:
                    candidates.append(
                        PruneCandidate(
                            path=p,
                            category="reports",
                            size_bytes=_dir_size(p),
                            age_days=round(age, 2),
                            reason=f"report artifact older than {retention.reports_days}d",
                        )
                    )

    if "profiles" in selected:
        prof_root = storage.root / "profiles"
        if prof_root.is_dir():
            for p in sorted(prof_root.iterdir()):
                mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=UTC)
                age = (ref_now - mtime).total_seconds() / 86400.0
                if age >= retention.profiles_days:
                    candidates.append(
                        PruneCandidate(
                            path=p,
                            category="profiles",
                            size_bytes=_dir_size(p),
                            age_days=round(age, 2),
                            reason=f"profile artifact older than {retention.profiles_days}d",
                        )
                    )

    if "cache" in selected:
        cache_root = storage.root / "cache"
        if cache_root.is_dir():
            for p in sorted(cache_root.iterdir()):
                if p.name == "run.lock":
                    continue
                mtime = datetime.fromtimestamp(p.stat().st_mtime, tz=UTC)
                age = (ref_now - mtime).total_seconds() / 86400.0
                if age >= retention.cache_days:
                    candidates.append(
                        PruneCandidate(
                            path=p,
                            category="cache",
                            size_bytes=_dir_size(p),
                            age_days=round(age, 2),
                            reason=f"cache artifact older than {retention.cache_days}d",
                        )
                    )

    return candidates


def execute_prune(
    storage: JsonStorage,
    candidates: Sequence[PruneCandidate],
    safety_cfg: SafetyConfig,
    *,
    dry_run: bool = True,
    interactive: bool = False,
    approval_token: str | None = None,
    actor: str | None = None,
) -> dict[str, Any]:
    """Preview or execute pruning through SafetyPolicy (dry-run by default)."""
    items = [
        {
            "path": str(c.path.relative_to(storage.root)),
            "category": c.category,
            "size_bytes": c.size_bytes,
            "age_days": c.age_days,
            "reason": c.reason,
        }
        for c in candidates
    ]
    total_bytes = sum(c.size_bytes for c in candidates)

    if dry_run or not candidates:
        return {
            "dry_run": dry_run,
            "deleted": False,
            "count": len(items),
            "total_bytes": total_bytes,
            "items": items,
        }

    policy = SafetyPolicy(
        safety_cfg,
        storage=storage,
        history_path=storage.root / "history" / "events.jsonl",
    )
    policy.enforce(
        SafetyAction(
            kind=ActionKind.DELETE_DATA,
            target=f"prune:{len(candidates)}_items",
            detail=f"Delete {len(candidates)} expired artifacts ({total_bytes} bytes)",
            reversible=False,
            approval_token=approval_token,
        ),
        interactive=interactive,
        actor=actor,
    )

    for c in candidates:
        if c.category not in ALLOWED_PRUNE_CATEGORIES:  # pragma: no cover - defensive guard
            raise ValueError(f"Refusing to delete protected category: {c.category}")
        if c.path.is_dir():
            shutil.rmtree(c.path)
        elif c.path.is_file():
            c.path.unlink()

    from caliper.storage import append_chained_event

    append_chained_event(
        storage.root / "history" / "events.jsonl",
        {
            "schema_version": "1.0",
            "event": "history_pruned",
            "created_at": utc_now_iso(),
            "count": len(items),
            "total_bytes": total_bytes,
        },
    )
    return {
        "dry_run": False,
        "deleted": True,
        "count": len(items),
        "total_bytes": total_bytes,
        "items": items,
    }
