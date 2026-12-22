"""L1 tamper-evident SHA-256 hash-chain writer shared by all layers (T5, D-39)."""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

from caliper.storage.locking import FileLock
from caliper.utils import utc_now_iso

GENESIS_HASH = "0" * 64


def canonical_json_bytes(obj: Any) -> bytes:
    """Serialize `obj` as canonical UTF-8 JSON (sorted keys, no extra whitespace)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def canonical_event_hash(event: dict[str, Any]) -> str:
    """Compute SHA-256 over canonical JSON of `event` excluding `chain.hash`."""
    copy_ev = copy.deepcopy(event)
    chain = copy_ev.get("chain")
    if isinstance(chain, dict):
        chain.pop("hash", None)
    return hashlib.sha256(canonical_json_bytes(copy_ev)).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    import time

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    delays = (0.01, 0.02, 0.05, 0.1)
    for attempt in range(len(delays) + 1):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt >= len(delays):
                raise
            time.sleep(delays[attempt])


def read_chain_tip(history_path: Path) -> tuple[int, str, bool]:
    """Return `(last_seq, last_hash, has_legacy_without_chain)` by seeking from EOF."""
    if not history_path.is_file():
        return 0, GENESIS_HASH, False
    size = history_path.stat().st_size
    if size == 0:
        return 0, GENESIS_HASH, False

    chunk_size = min(size, 65536)
    with history_path.open("rb") as fh:
        fh.seek(size - chunk_size)
        tail = fh.read().decode("utf-8", errors="replace")
    lines = tail.splitlines()
    if size > chunk_size and lines:
        lines = lines[1:]
    saw_legacy = False
    for raw_line in reversed(lines):
        line = raw_line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        chain = rec.get("chain") if isinstance(rec, dict) else None
        if isinstance(chain, dict) and "seq" in chain and "hash" in chain:
            return int(chain["seq"]), str(chain["hash"]), False
        saw_legacy = True

    if size <= chunk_size:
        if saw_legacy:
            return 0, sha256_file(history_path), True
        return 0, GENESIS_HASH, False

    last_seq = 0
    last_hash = GENESIS_HASH
    saw_chained = False
    with history_path.open("r", encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            chain = rec.get("chain") if isinstance(rec, dict) else None
            if isinstance(chain, dict) and "seq" in chain and "hash" in chain:
                saw_chained = True
                last_seq = int(chain["seq"])
                last_hash = str(chain["hash"])
            else:
                saw_legacy = True

    if saw_legacy and not saw_chained:
        return 0, sha256_file(history_path), True
    return last_seq, last_hash, False


def _append_line(history_path: Path, record: dict[str, Any]) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    needs_newline = False
    if history_path.is_file() and history_path.stat().st_size > 0:
        with history_path.open("rb") as rf:
            rf.seek(-1, os.SEEK_END)
            needs_newline = rf.read(1) != b"\n"
    with history_path.open("a", encoding="utf-8", newline="\n") as fh:
        if needs_newline:
            fh.write("\n")
        fh.write(json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())


def append_chained_event(
    history_path: Path,
    event: dict[str, Any],
    *,
    checkpoint_path: Path | None = None,
    record_path: Path | None = None,
    record_rel_path: str | None = None,
) -> dict[str, Any]:
    """Append `event` with `chain={seq, prev_hash, hash}`, preserving legacy lines untouched."""
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(history_path.with_name(f".{history_path.name}.lock")):
        last_seq, last_hash, needs_chain_start = read_chain_tip(history_path)

        if needs_chain_start:
            start_ev: dict[str, Any] = {
                "schema_version": "1.0",
                "event": "chain_started",
                "created_at": utc_now_iso(),
                "chain": {"seq": 1, "prev_hash": last_hash},
            }
            start_ev["chain"]["hash"] = canonical_event_hash(start_ev)
            _append_line(history_path, start_ev)
            last_seq = 1
            last_hash = start_ev["chain"]["hash"]

        ev = copy.deepcopy(event)
        if record_path is not None and record_path.is_file():
            ev["record_sha256"] = sha256_file(record_path)
            if record_rel_path is not None:
                ev["record_rel_path"] = record_rel_path

        seq = last_seq + 1
        ev["chain"] = {"seq": seq, "prev_hash": last_hash}
        ev_hash = canonical_event_hash(ev)
        ev["chain"]["hash"] = ev_hash
        _append_line(history_path, ev)

        if checkpoint_path is not None:
            write_json_atomic(
                checkpoint_path,
                {
                    "seq": seq,
                    "hash": ev_hash,
                    "count": seq,
                    "written_at": utc_now_iso(),
                },
            )
        return ev
