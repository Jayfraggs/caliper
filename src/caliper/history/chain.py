"""Tamper-evident SHA-256 hash chain over `history/events.jsonl` (T5, D-39).

Honest scope: this makes history **tamper-evident, not tamper-proof**. An actor
who rewrites the entire file and all hashes consistently without an external
checkpoint cannot be detected.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from caliper.storage.chain import (
    GENESIS_HASH,
    append_chained_event,
    canonical_event_hash,
    canonical_json_bytes,
)
from caliper.storage.chain import sha256_file as _sha256_file
from caliper.storage.chain import write_json_atomic as _write_json_atomic
from caliper.utils import utc_now_iso

__all__ = [
    "GENESIS_HASH",
    "append_chained_event",
    "canonical_event_hash",
    "canonical_json_bytes",
    "seal_checkpoint",
    "verify_history_chain",
]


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

    try:
        raw_lines = history_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        breaks.append(
            {
                "line": 0,
                "kind": "invalid_encoding",
                "message": f"Cannot decode history file as UTF-8: {exc}",
            }
        )
        return {
            "ok": False,
            "legacy_count": 0,
            "chained_count": 0,
            "tip_seq": None,
            "tip_hash": None,
            "breaks": breaks,
        }

    for line_no, raw_line in enumerate(raw_lines, start=1):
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


def seal_checkpoint(
    history_path: Path,
    output_path: Path,
    *,
    project_root: Path | None = None,
) -> dict[str, Any]:
    """Verify the chain and write a portable checkpoint JSON file."""
    report = verify_history_chain(history_path, project_root=project_root)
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
