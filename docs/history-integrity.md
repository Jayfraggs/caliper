# Tamper-Evident History (T5)

> **Honest scope:** Caliper's hash chain makes history **tamper-evident, not tamper-proof**. An actor who rewrites the entire file and recomputes all hashes without an external checkpoint cannot be detected. The goal is catching accidental corruption, partial edits, deleted records, reordering, and casual falsification.

## Chain Format ([`chain.py`](../src/caliper/history/chain.py))

Each chained event in `.caliper/history/events.jsonl` includes:

```json
"chain": {"seq": 1, "prev_hash": "<sha256>", "hash": "<sha256>"}
```

- `hash = sha256(canonical_json(event without chain.hash))`
- Canonical JSON: UTF-8, `sort_keys=True`, `separators=(",", ":")`.
- Events referencing a stored record may also include `record_sha256` and `record_rel_path`.
- **Legacy region:** Existing unchained lines are never rewritten. The first chained append writes a `chain_started` event whose `prev_hash` is the SHA-256 of the legacy file bytes up to that point.

## Checkpoints & Sealing

- `append_chained_event(..., checkpoint_path=...)` atomically updates `.caliper/history/checkpoint.json`.
- `seal_checkpoint(history_path, output_path)` verifies the chain first and writes a portable `{seq, hash, count, written_at}` checkpoint suitable for committing to Git or CI logs.
- Cryptographic signing is out of scope for V2 (candidate V3 item).

## Independent Verification (Python)

```python
import copy, hashlib, json
ev = json.loads(line)
got = ev["chain"].pop("hash")
calc = hashlib.sha256(json.dumps(ev, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
assert got == calc
```

## CLI Commands & 50k-Event Verification Benchmark

```bash
caliper history seal --output checkpoint.json
caliper history events --verify
caliper validate --checkpoint checkpoint.json
```

Measured on **2026-12-22** (`Linux devbox`, Python `3.12.16`): generating and chaining `50,000` events took **`1.50s`**, and streaming `verify_history_chain` took **`1.53s`**.
