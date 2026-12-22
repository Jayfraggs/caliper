"""Tamper-evident SHA-256 hash chain over `history/events.jsonl` (T5, D-39).

Honest scope: this makes history **tamper-evident, not tamper-proof**. An actor
who rewrites the entire file and all hashes consistently without an external
checkpoint cannot be detected.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path
from typing import Any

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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp.{os.getpid()}")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _read_tip(history_path: Path) -> tuple[int, str, bool]:
    """Return `(last_seq, last_hash, has_legacy_without_chain)` by scanning `history_path`."""
    if not history_path.is_file() or history_path.stat().st_size == 0:
        return 0, GENESIS_HASH, False

    last_seq = 0
    last_hash = GENESIS_HASH
    saw_chained = False
    saw_legacy = False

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
        return 0, _sha256_file(history_path), True
    return last_seq, last_hash, False


def _append_line(history_path: Path, record: dict[str, Any]) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with history_path.open("a", encoding="utf-8", newline="\n") as fh:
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
    last_seq, last_hash, needs_chain_start = _read_tip(history_path)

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
        ev["record_sha256"] = _sha256_file(record_path)
        if record_rel_path is not None:
            ev["record_rel_path"] = record_rel_path

    seq = last_seq + 1
    ev["chain"] = {"seq": seq, "prev_hash": last_hash}
    ev_hash = canonical_event_hash(ev)
    ev["chain"]["hash"] = ev_hash
    _append_line(history_path, ev)

    if checkpoint_path is not None:
        _write_json_atomic(
            checkpoint_path,
            {
                "seq": seq,
                "hash": ev_hash,
                "count": seq,
                "written_at": utc_now_iso(),
            },
        )
    return ev


def verify_history_chain(
    history_path: Path,
    *,
    checkpoint: dict[str, Any] | None = None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Stream-verify `history/events.jsonl` chain integrity, record hashes, and checkpoint."""
    breaks: list[dict[str, Any]] = []
    legacy_count = 0
    chained_count = 0
    expected_seq = 1
    expected_prev: str | None = None
    tip_seq: int | None = None
    tip_hash: str | None = None
    saw_chained = False

    if not history_path.is_file():
        if checkpoint is not None:
            breaks.append(
                {
                    "line": 0,
                    "kind": "checkpoint_mismatch",
                    "message": "History file missing while checkpoint expects records.",
                }
            )
        return {
            "ok": not breaks,
            "legacy_count": 0,
            "chained_count": 0,
            "tip_seq": None,
            "tip_hash": None,
            "breaks": breaks,
        }

    with history_path.open("r", encoding="utf-8") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                rec = json.loads(stripped)
            except json.JSONDecodeError as exc:
                breaks.append(
                    {
                        "line": line_no,
                        "kind": "invalid_json",
                        "message": f"Malformed or truncated JSONL line: {exc.msg}",
                    }
                )
                continue

            chain = rec.get("chain") if isinstance(rec, dict) else None
            if not isinstance(chain, dict):
                if saw_chained:
                    breaks.append(
                        {
                            "line": line_no,
                            "kind": "unchained_after_chain_start",
                            "message": "Unchained event appeared after hash chain started.",
                        }
                    )
                else:
                    legacy_count += 1
                continue

            saw_chained = True
            chained_count += 1
            seq = chain.get("seq")
            prev_h = chain.get("prev_hash")
            got_h = chain.get("hash")

            if seq != expected_seq:
                breaks.append(
                    {
                        "line": line_no,
                        "kind": "seq_mismatch",
                        "message": f"Expected seq={expected_seq}, got seq={seq!r}.",
                    }
                )
            if expected_prev is not None and prev_h != expected_prev:
                breaks.append(
                    {
                        "line": line_no,
                        "kind": "prev_hash_mismatch",
                        "message": f"prev_hash mismatch at seq={seq}.",
                    }
                )
            calc_h = canonical_event_hash(rec)
            if got_h != calc_h:
                breaks.append(
                    {
                        "line": line_no,
                        "kind": "hash_mismatch",
                        "message": f"Event hash mismatch at line {line_no} (seq={seq}).",
                    }
                )

            if (
                project_root is not None
                and isinstance(rec.get("record_sha256"), str)
                and isinstance(rec.get("record_rel_path"), str)
            ):
                target = project_root / rec["record_rel_path"]
                if not target.is_file():
                    breaks.append(
                        {
                            "line": line_no,
                            "kind": "record_missing",
                            "message": f"Referenced record missing: {rec['record_rel_path']}",
                        }
                    )
                else:
                    actual_sha = _sha256_file(target)
                    if actual_sha != rec["record_sha256"]:
                        breaks.append(
                            {
                                "line": line_no,
                                "kind": "record_hash_mismatch",
                                "message": (
                                    f"Record {rec['record_rel_path']} modified "
                                    f"(expected {rec['record_sha256']}, got {actual_sha})."
                                ),
                            }
                        )

            expected_seq = (int(seq) + 1) if isinstance(seq, int) else (expected_seq + 1)
            expected_prev = str(got_h)
            tip_seq = int(seq) if isinstance(seq, int) else tip_seq
            tip_hash = str(got_h)

    if checkpoint is not None:
        cp_seq = checkpoint.get("seq")
        cp_hash = checkpoint.get("hash")
        if tip_seq is None or (isinstance(cp_seq, int) and tip_seq < cp_seq):
            breaks.append(
                {
                    "line": 0,
                    "kind": "checkpoint_truncation",
                    "message": (
                        f"History tail truncated: tip seq={tip_seq} < checkpoint seq={cp_seq}."
                    ),
                }
            )
        elif tip_seq == cp_seq and tip_hash != cp_hash:
            breaks.append(
                {
                    "line": 0,
                    "kind": "checkpoint_mismatch",
                    "message": f"Tip hash mismatch against checkpoint at seq={cp_seq}.",
                }
            )

    return {
        "ok": not breaks,
        "legacy_count": legacy_count,
        "chained_count": chained_count,
        "tip_seq": tip_seq,
        "tip_hash": tip_hash,
        "breaks": breaks,
    }


def seal_checkpoint(history_path: Path, output_path: Path) -> dict[str, Any]:
    """Verify the chain and write a portable checkpoint JSON file."""
    report = verify_history_chain(history_path)
    if not report["ok"]:
        raise ValueError(f"Refusing to seal broken history chain: {report['breaks'][0]['message']}")
    cp: dict[str, Any] = {
        "seq": report["tip_seq"] or 0,
        "hash": report["tip_hash"] or GENESIS_HASH,
        "count": report["chained_count"],
        "written_at": utc_now_iso(),
    }
    _write_json_atomic(output_path, cp)
    return cp
