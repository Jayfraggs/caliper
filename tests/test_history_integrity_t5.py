"""Tests for T5: tamper-evident hash chain, full tamper matrix, legacy region, and checkpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from caliper.history.chain import (
    append_chained_event,
    seal_checkpoint,
    verify_history_chain,
)


def _write_chain(history_path: Path, checkpoint_path: Path, count: int = 4) -> None:
    for i in range(count):
        append_chained_event(
            history_path,
            {"event": "benchmark_run", "id": f"evt-{i}", "value": i},
            checkpoint_path=checkpoint_path,
        )


def test_tamper_matrix(tmp_path: Path) -> None:
    history = tmp_path / "events.jsonl"
    checkpoint = tmp_path / "checkpoint.json"
    _write_chain(history, checkpoint, count=4)

    ok = verify_history_chain(history, checkpoint=json.loads(checkpoint.read_text()))
    assert ok["ok"] is True
    assert ok["chained_count"] == 4
    assert ok["legacy_count"] == 0

    lines = history.read_text(encoding="utf-8").splitlines()

    # 1. Edit a field
    edited = lines.copy()
    rec = json.loads(edited[1])
    rec["value"] = 999
    edited[1] = json.dumps(rec)
    p = tmp_path / "edited.jsonl"
    p.write_text("\n".join(edited) + "\n", encoding="utf-8")
    r_edit = verify_history_chain(p)
    assert not r_edit["ok"] and any(b["kind"] == "hash_mismatch" for b in r_edit["breaks"])

    # 2. Delete a middle line
    mid = lines[:1] + lines[2:]
    p_mid = tmp_path / "mid.jsonl"
    p_mid.write_text("\n".join(mid) + "\n", encoding="utf-8")
    r_mid = verify_history_chain(p_mid)
    assert not r_mid["ok"] and any(b["kind"] == "seq_mismatch" for b in r_mid["breaks"])

    # 3. Delete last line (caught by checkpoint)
    tail = lines[:-1]
    p_tail = tmp_path / "tail.jsonl"
    p_tail.write_text("\n".join(tail) + "\n", encoding="utf-8")
    r_tail = verify_history_chain(p_tail, checkpoint=json.loads(checkpoint.read_text()))
    assert not r_tail["ok"] and any(b["kind"] == "checkpoint_truncation" for b in r_tail["breaks"])

    # 4. Swap two lines
    swapped = [lines[0], lines[2], lines[1], lines[3]]
    p_swap = tmp_path / "swap.jsonl"
    p_swap.write_text("\n".join(swapped) + "\n", encoding="utf-8")
    assert not verify_history_chain(p_swap)["ok"]

    # 5. Duplicate a line
    dup = lines + [lines[-1]]
    p_dup = tmp_path / "dup.jsonl"
    p_dup.write_text("\n".join(dup) + "\n", encoding="utf-8")
    assert not verify_history_chain(p_dup)["ok"]

    # 6. Truncate final line mid-JSON
    p_trunc = tmp_path / "trunc.jsonl"
    p_trunc.write_text("\n".join(lines) + '\n{"event":"partial', encoding="utf-8")
    r_trunc = verify_history_chain(p_trunc)
    assert not r_trunc["ok"] and any(b["kind"] == "invalid_json" for b in r_trunc["breaks"])


def test_legacy_region_and_record_hash_and_seal(tmp_path: Path) -> None:
    history = tmp_path / "events.jsonl"
    history.write_text('{"event":"legacy","id":"old-1"}\n', encoding="utf-8")
    rec_file = tmp_path / "run.json"
    rec_file.write_text('{"id":"run-1","ms":10.0}\n', encoding="utf-8")

    append_chained_event(
        history,
        {"event": "benchmark_run", "id": "evt-new"},
        record_path=rec_file,
        record_rel_path="run.json",
    )
    res = verify_history_chain(history, project_root=tmp_path)
    assert res["ok"] is True
    assert res["legacy_count"] == 1
    assert res["chained_count"] == 2  # chain_started + evt-new

    # Seal portable checkpoint succeeds on valid chain
    seal_path = tmp_path / "sealed.json"
    sealed = seal_checkpoint(history, seal_path)
    assert sealed["seq"] == 2
    assert seal_path.is_file()

    # Modifying referenced record file triggers record_hash_mismatch
    rec_file.write_text('{"id":"run-1","ms":1.0}\n', encoding="utf-8")
    tampered = verify_history_chain(history, project_root=tmp_path)
    assert not tampered["ok"]
    assert any(b["kind"] == "record_hash_mismatch" for b in tampered["breaks"])

    # Refuses to seal a broken chain
    history.write_text(history.read_text() + "{broken\n", encoding="utf-8")
    with pytest.raises(ValueError, match="broken history chain"):
        seal_checkpoint(history, tmp_path / "bad-seal.json")
