"""Tests for atomic JsonStorage, locking, corruption detection, and concurrency."""

from __future__ import annotations

import json
import multiprocessing
import os
from pathlib import Path

import pytest

from caliper.storage import (
    FileLock,
    JsonStorage,
    LockTimeoutError,
    StorageCorruptError,
    StorageExistsError,
    UnsupportedSchemaError,
)


def _worker_append(jsonl_path_str: str, worker_id: int, count: int) -> None:
    path = Path(jsonl_path_str)
    storage = JsonStorage(path.parent.parent)
    for i in range(count):
        storage.append_jsonl(path, {"worker": worker_id, "seq": i})


def test_ensure_layout_and_orphan_cleanup(tmp_path: Path) -> None:
    caliper_dir = tmp_path / ".caliper"
    caliper_dir.mkdir()
    orphan = caliper_dir / "project.json.tmp.99999.abcd"
    orphan.write_text("partial", encoding="utf-8")

    storage = JsonStorage(caliper_dir)
    storage.ensure_layout()
    assert not orphan.exists()
    assert (caliper_dir / ".gitignore").is_file()
    assert (caliper_dir / "baselines").is_dir()


def test_atomic_write_interruption_preserves_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    target = tmp_path / ".caliper" / "project.json"
    storage.write_json_atomic(target, {"schema_version": "1.0", "value": "original"})

    def _boom(_src: Path, _dst: Path) -> None:
        raise OSError("simulated crash before replace")

    monkeypatch.setattr("caliper.storage.json_storage._replace_with_retry", _boom)
    with pytest.raises(OSError, match="simulated crash"):
        storage.write_json_atomic(target, {"schema_version": "1.0", "value": "new"})

    assert storage.read_json(target)["value"] == "original"
    assert not list((tmp_path / ".caliper").glob("*.tmp.*"))


def test_exclusive_create_never_overwrites(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    rec = tmp_path / ".caliper" / "baselines" / "base-1.json"
    storage.create_exclusive_json(rec, {"schema_version": "1.0", "v": 1})
    with pytest.raises(StorageExistsError):
        storage.create_exclusive_json(rec, {"schema_version": "1.0", "v": 2})


def test_corrupt_json_and_unsupported_schema(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    bad = tmp_path / ".caliper" / "bad.json"
    bad.parent.mkdir(parents=True)
    bad.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(StorageCorruptError, match="bad.json"):
        storage.read_json(bad)

    future = tmp_path / ".caliper" / "future.json"
    future.write_text(json.dumps({"schema_version": "9.0"}), encoding="utf-8")
    with pytest.raises(UnsupportedSchemaError, match="9.0"):
        storage.read_json(future)


def test_jsonl_tolerates_single_truncated_trailing_line(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    log_path = tmp_path / ".caliper" / "history" / "events.jsonl"
    storage.append_jsonl(log_path, {"id": "1"})
    storage.append_jsonl(log_path, {"id": "2"})
    with log_path.open("a", encoding="utf-8") as f:
        f.write('{"id": "3", "broken": ')

    records, warnings = storage.read_jsonl(log_path)
    assert [r["id"] for r in records] == ["1", "2"]
    assert len(warnings) == 1
    assert "truncated trailing JSONL line" in warnings[0]


@pytest.mark.slow
def test_concurrent_multiprocessing_jsonl_appends(tmp_path: Path) -> None:
    storage = JsonStorage(tmp_path / ".caliper")
    storage.ensure_layout()
    log_path = tmp_path / ".caliper" / "history" / "events.jsonl"

    ctx = multiprocessing.get_context("spawn")
    procs = [ctx.Process(target=_worker_append, args=(str(log_path), wid, 20)) for wid in range(4)]
    for p in procs:
        p.start()
    for p in procs:
        p.join(timeout=15)
        assert p.exitcode == 0

    records, warnings = storage.read_jsonl(log_path)
    assert warnings == []
    assert len(records) == 80


def test_lock_timeout_and_stale_lock_cleanup(tmp_path: Path) -> None:
    lock_path = tmp_path / "test.lock"
    # Stale lock with impossible/dead PID
    lock_path.write_text(json.dumps({"pid": 99999999}), encoding="utf-8")
    with FileLock(lock_path, timeout_seconds=0.5):
        pass
    data = json.loads(lock_path.read_text(encoding="utf-8"))
    assert data["pid"] == os.getpid()

    # Active lock held by another process -> timeout
    ctx = multiprocessing.get_context("spawn")
    ready = ctx.Event()
    release = ctx.Event()

    proc = ctx.Process(target=_hold_lock, args=(str(lock_path), ready, release))
    proc.start()
    try:
        assert ready.wait(timeout=5)
        with pytest.raises(LockTimeoutError):
            FileLock(lock_path, timeout_seconds=0.2, poll_interval=0.02).acquire()
    finally:
        release.set()
        proc.join(timeout=5)


def _hold_lock(lock_path_str: str, ready: object, release: object) -> None:
    with FileLock(Path(lock_path_str), timeout_seconds=5.0):
        ready.set()  # type: ignore[attr-defined]
        release.wait(timeout=5)  # type: ignore[attr-defined]
