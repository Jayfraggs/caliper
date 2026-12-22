"""Optional, rebuildable SQLite index over canonical JSON/JSONL history (L8)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from caliper.history.queries import (
    query_baselines,
    query_events,
    query_experiments,
    query_profiles,
    query_regressions,
    query_runs,
)
from caliper.storage import JsonStorage


def index_db_path(storage: JsonStorage) -> Path:
    return storage.root / "database" / "caliper.sqlite"


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS runs (
            id TEXT PRIMARY KEY,
            definition_name TEXT NOT NULL,
            status TEXT NOT NULL,
            environment_id TEXT NOT NULL,
            started_at TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS baselines (
            id TEXT PRIMARY KEY,
            benchmark_name TEXT NOT NULL,
            benchmark_id TEXT NOT NULL,
            is_current INTEGER NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS experiments (
            id TEXT PRIMARY KEY,
            benchmark_name TEXT NOT NULL,
            state TEXT NOT NULL,
            decision TEXT,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS profiles (
            id TEXT PRIMARY KEY,
            tool TEXT NOT NULL,
            mode TEXT NOT NULL,
            started_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS regressions (
            comparison_id TEXT PRIMARY KEY,
            benchmark TEXT NOT NULL,
            metric TEXT NOT NULL,
            baseline_id TEXT NOT NULL,
            candidate_id TEXT NOT NULL,
            verdict TEXT NOT NULL,
            evaluated_at TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events (
            rowid_seq INTEGER PRIMARY KEY AUTOINCREMENT,
            event TEXT NOT NULL,
            created_at TEXT NOT NULL,
            payload_json TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chain_meta (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )


def rebuild_index(storage: JsonStorage) -> dict[str, int]:
    """Rebuild `.caliper/database/caliper.sqlite` strictly from canonical JSON/JSONL."""
    db_path = index_db_path(storage)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = db_path.with_name(".caliper.sqlite.tmp")
    if tmp_path.exists():
        tmp_path.unlink()

    runs = query_runs(storage, limit=0)
    baselines = query_baselines(storage)
    experiments = query_experiments(storage, limit=0)
    profiles = query_profiles(storage, limit=0)
    regressions = query_regressions(storage, limit=0)
    events = query_events(storage, limit=0)

    conn = sqlite3.connect(tmp_path)
    try:
        _init_schema(conn)
        with conn:
            conn.executemany(
                "INSERT INTO runs "
                "(id, definition_name, status, environment_id, started_at, payload_json) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        r.id,
                        r.definition_name,
                        r.status.value,
                        r.environment_id,
                        r.started_at.isoformat(),
                        r.model_dump_json(),
                    )
                    for r in runs
                ],
            )
            conn.executemany(
                "INSERT INTO baselines (id, benchmark_name, benchmark_id, is_current, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        str(b["id"]),
                        str(b["benchmark_name"]),
                        str(b["benchmark_id"]),
                        1 if b.get("is_current") else 0,
                        str(b.get("created_at", "")),
                    )
                    for b in baselines
                ],
            )
            conn.executemany(
                "INSERT INTO experiments (id, benchmark_name, state, decision, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        str(e["id"]),
                        str(e["benchmark_name"]),
                        str(e["state"]),
                        str(e["decision"]) if e.get("decision") is not None else None,
                        str(e.get("created_at", "")),
                    )
                    for e in experiments
                ],
            )
            conn.executemany(
                "INSERT INTO profiles (id, tool, mode, started_at) VALUES (?, ?, ?, ?)",
                [(p.id, p.tool, p.mode.value, p.started_at.isoformat()) for p in profiles],
            )
            conn.executemany(
                "INSERT INTO regressions "
                "(comparison_id, benchmark, metric, baseline_id, candidate_id, "
                "verdict, evaluated_at, payload_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        str(rg["comparison_id"]),
                        str(rg["benchmark"]),
                        str(rg["metric"]),
                        str(rg["baseline_id"]),
                        str(rg["candidate_id"]),
                        str(rg["verdict"]),
                        str(rg.get("evaluated_at", "")),
                        json.dumps(rg, separators=(",", ":")),
                    )
                    for rg in regressions
                ],
            )
            conn.executemany(
                "INSERT INTO events (event, created_at, payload_json) VALUES (?, ?, ?)",
                [
                    (
                        str(ev.get("event", "")),
                        str(ev.get("created_at", "")),
                        json.dumps(ev, separators=(",", ":")),
                    )
                    for ev in events
                ],
            )
            tip_seq = ""
            tip_hash = ""
            for ev in reversed(events):
                chain = ev.get("chain")
                if isinstance(chain, dict) and "seq" in chain and "hash" in chain:
                    tip_seq = str(chain["seq"])
                    tip_hash = str(chain["hash"])
                    break
            conn.executemany(
                "INSERT OR REPLACE INTO chain_meta (key, value) VALUES (?, ?)",
                [("tip_seq", tip_seq), ("tip_hash", tip_hash)],
            )
    finally:
        conn.close()

    tmp_path.replace(db_path)
    return {
        "runs": len(runs),
        "baselines": len(baselines),
        "experiments": len(experiments),
        "profiles": len(profiles),
        "regressions": len(regressions),
        "events": len(events),
    }


def query_runs_indexed(
    storage: JsonStorage,
    *,
    benchmark: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """Query runs from SQLite if healthy, otherwise fall back to canonical JSON."""
    db_path = index_db_path(storage)
    if db_path.is_file():
        try:
            conn = sqlite3.connect(db_path)
            try:
                clauses: list[str] = []
                params: list[Any] = []
                if benchmark is not None:
                    clauses.append("definition_name = ?")
                    params.append(benchmark)
                if status is not None:
                    clauses.append("status = ?")
                    params.append(status)
                where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
                sql = f"SELECT payload_json FROM runs {where} ORDER BY started_at ASC"
                rows = conn.execute(sql, params).fetchall()
                parsed = [json.loads(r[0]) for r in rows]
                return parsed[-limit:] if limit > 0 else parsed
            finally:
                conn.close()
        except sqlite3.DatabaseError:
            pass

    from caliper.benchmarking import BenchmarkStatus

    st = BenchmarkStatus(status) if status is not None else None
    return [
        r.model_dump(mode="json")
        for r in query_runs(storage, benchmark=benchmark, status=st, limit=limit)
    ]


def check_index_drift(storage: JsonStorage) -> list[str]:
    """Compare SQLite index against canonical JSON/JSONL and report any drift."""
    db_path = index_db_path(storage)
    if not db_path.is_file():
        return []
    errors: list[str] = []
    try:
        conn = sqlite3.connect(db_path)
        try:
            idx_runs = {r[0] for r in conn.execute("SELECT id FROM runs").fetchall()}
            idx_exps = {r[0] for r in conn.execute("SELECT id FROM experiments").fetchall()}
            idx_profs = {r[0] for r in conn.execute("SELECT id FROM profiles").fetchall()}
            idx_regs = {
                r[0] for r in conn.execute("SELECT comparison_id FROM regressions").fetchall()
            }
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        return [f"SQLite index unreadable/corrupt ({db_path}): {exc}"]

    canon_runs = {r.id for r in query_runs(storage, limit=0)}
    canon_exps = {str(e["id"]) for e in query_experiments(storage, limit=0)}
    canon_profs = {p.id for p in query_profiles(storage, limit=0)}
    canon_regs = {str(r["comparison_id"]) for r in query_regressions(storage, limit=0)}

    if idx_runs != canon_runs:
        errors.append(
            f"SQLite index drift in runs: index={len(idx_runs)} canonical={len(canon_runs)}"
        )
    if idx_exps != canon_exps:
        errors.append(
            f"SQLite index drift in experiments: index={len(idx_exps)} canonical={len(canon_exps)}"
        )
    if idx_profs != canon_profs:
        errors.append(
            f"SQLite index drift in profiles: index={len(idx_profs)} canonical={len(canon_profs)}"
        )
    if idx_regs != canon_regs:
        errors.append(
            f"SQLite index drift in regressions: index={len(idx_regs)} canonical={len(canon_regs)}"
        )
    return errors
