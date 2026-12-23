"""Canonical JSON/JSONL history, trend, and environment-diff queries (L8)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from caliper.benchmarking import BenchmarkRun, BenchmarkStatus, BenchmarkStore
from caliper.environment import EnvironmentRecord, compare_environments
from caliper.profiling.models import ProfileRecord
from caliper.storage import JsonStorage

HISTORICAL_EVIDENCE_LABEL = "historical records are evidence, not universal truths"
_SPARK_CHARS = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float]) -> str:
    if not values:
        return ""
    lo = min(values)
    hi = max(values)
    if hi <= lo:
        return _SPARK_CHARS[3] * len(values)
    span = hi - lo
    return "".join(
        _SPARK_CHARS[min(len(_SPARK_CHARS) - 1, int(((v - lo) / span) * (len(_SPARK_CHARS) - 1)))]
        for v in values
    )


def query_runs(
    storage: JsonStorage,
    *,
    benchmark: str | None = None,
    status: BenchmarkStatus | None = None,
    since: datetime | None = None,
    limit: int = 50,
) -> list[BenchmarkRun]:
    """Query canonical benchmark runs."""
    runs = BenchmarkStore(storage).list_runs(
        definition_name=benchmark,
        status=status,
        since=since,
    )
    if limit > 0:
        return runs[-limit:]
    return runs


def query_baselines(
    storage: JsonStorage,
    *,
    benchmark: str | None = None,
) -> list[dict[str, Any]]:
    """Query current and superseded baseline records."""
    base_root = storage.root / "baselines"
    if not base_root.is_dir():
        return []
    out: list[dict[str, Any]] = []
    dirs = (
        [base_root / benchmark]
        if benchmark
        else sorted(p for p in base_root.iterdir() if p.is_dir())
    )
    for bdir in dirs:
        if not bdir.is_dir():
            continue
        cur_ptr = bdir / "current.json"
        cur_id: str | None = None
        if cur_ptr.is_file():
            cur_id = str(storage.read_json(cur_ptr).get("baseline_id") or "")
        for p in sorted(bdir.glob("base-*.json")):
            data = storage.read_json(p)
            data["is_current"] = data.get("id") == cur_id
            out.append(data)
    out.sort(key=lambda d: str(d.get("created_at", "")))
    return out


def query_experiments(
    storage: JsonStorage,
    *,
    state: str | None = None,
    decision: str | None = None,
    benchmark: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Query canonical experiment records from `.caliper/experiments/`."""
    exp_dir = storage.root / "experiments"
    if not exp_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(exp_dir.glob("exp-*.json")):
        rec = storage.read_json(p)
        if state is not None and rec.get("state") != state:
            continue
        if decision is not None and rec.get("decision") != decision:
            continue
        if benchmark is not None and rec.get("benchmark_name") != benchmark:
            continue
        out.append(rec)
    out.sort(key=lambda d: str(d.get("created_at", "")))
    if limit > 0:
        return out[-limit:]
    return out


def query_profiles(
    storage: JsonStorage,
    *,
    limit: int = 50,
) -> list[ProfileRecord]:
    """Query canonical profile records from `.caliper/profiles/`."""
    prof_dir = storage.root / "profiles"
    if not prof_dir.is_dir():
        return []
    out: list[ProfileRecord] = []
    for p in sorted(prof_dir.glob("prof-*.json")):
        out.append(ProfileRecord.model_validate(storage.read_json(p)))
    out.sort(key=lambda r: r.started_at)
    if limit > 0:
        return out[-limit:]
    return out


def query_regressions(
    storage: JsonStorage,
    *,
    benchmark: str | None = None,
    verdict: str | None = None,
    since: datetime | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Query canonical regression comparison records from `.caliper/regressions/`."""
    reg_dir = storage.root / "regressions"
    if not reg_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for p in sorted(reg_dir.glob("cmp-*.json")):
        rec = storage.read_json(p)
        if benchmark is not None and rec.get("benchmark") != benchmark:
            continue
        if verdict is not None and str(rec.get("verdict", "")).upper() != verdict.upper():
            continue
        if since is not None:
            ev_raw = str(rec.get("evaluated_at", ""))
            if not ev_raw or datetime.fromisoformat(ev_raw.replace("Z", "+00:00")) < since:
                continue
        out.append(rec)
    out.sort(key=lambda d: str(d.get("evaluated_at", "")))
    if limit > 0:
        return out[-limit:]
    return out


def query_events(
    storage: JsonStorage,
    *,
    event_type: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    """Stream canonical events from `.caliper/history/events.jsonl`."""
    events_path = storage.root / "history" / "events.jsonl"
    if not events_path.is_file():
        return []
    out: list[dict[str, Any]] = []
    with events_path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(item, dict):
                continue
            if event_type is not None and item.get("event") != event_type:
                continue
            out.append(item)
    if limit > 0:
        return out[-limit:]
    return out


def query_env_diff(
    storage: JsonStorage,
    run_a_id: str,
    run_b_id: str,
) -> dict[str, Any]:
    """Compare environments between two benchmark runs."""
    store = BenchmarkStore(storage)
    run_a = store.get_run(run_a_id)
    run_b = store.get_run(run_b_id)
    env_a = EnvironmentRecord.model_validate(
        storage.read_json(store.env_path(run_a.environment_id))
    )
    env_b = EnvironmentRecord.model_validate(
        storage.read_json(store.env_path(run_b.environment_id))
    )
    cmp = compare_environments(env_a, env_b)
    return {
        "run_a": run_a.id,
        "run_b": run_b.id,
        "environment_a": env_a.id,
        "environment_b": env_b.id,
        "comparability": cmp.model_dump(mode="json"),
    }


def query_trends(
    storage: JsonStorage,
    benchmark: str,
    metric: str = "duration_ms",
    *,
    limit: int = 50,
) -> dict[str, Any]:
    """Build a time series trend view with intervals, sample counts, env changes, and flags."""
    runs = query_runs(storage, benchmark=benchmark, limit=limit)
    points: list[dict[str, Any]] = []
    medians: list[float] = []
    prev_env: str | None = None

    for run in runs:
        summary = run.summaries.get(metric)
        if summary is None or summary.median is None:
            continue
        ci_lower = summary.median_ci.lower if summary.median_ci else None
        ci_upper = summary.median_ci.upper if summary.median_ci else None
        env_changed = prev_env is not None and run.environment_id != prev_env
        prev_env = run.environment_id
        medians.append(summary.median)
        points.append(
            {
                "run_id": run.id,
                "started_at": run.started_at.isoformat(),
                "status": run.status.value,
                "median": summary.median,
                "unit": summary.unit,
                "ci_lower": ci_lower,
                "ci_upper": ci_upper,
                "sample_count": summary.count,
                "environment_id": run.environment_id,
                "env_changed": env_changed,
                "flags": [f.code for f in run.reliability_flags],
            }
        )

    return {
        "disclaimer": HISTORICAL_EVIDENCE_LABEL,
        "benchmark": benchmark,
        "metric": metric,
        "points": points,
        "sparkline": _sparkline(medians),
    }
