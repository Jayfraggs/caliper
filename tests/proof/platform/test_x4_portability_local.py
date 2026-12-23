"""X4 Group G-6: Local store portability produce/consume test (F6, G3)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from proof.portability_store import consume, produce


@pytest.mark.proof
@pytest.mark.os_scope
@pytest.mark.requirement("F6", "G3")
def test_store_produce_consume_and_cross_os_env_never_fails(tmp_path: Path) -> None:
    store_a = tmp_path / "store-a"
    store_b = tmp_path / "store-b"
    produce(store_a, "os-a")
    produce(store_b, "os-b")

    # Simulate OS B environment metadata being a different OS with a distinct env ID
    new_env_id = "env-otheros00001"
    for ep in list((store_b / ".caliper" / "environments").glob("env-*.json")):
        data = json.loads(ep.read_text(encoding="utf-8"))
        data["id"] = new_env_id
        data["os_name"] = "windows" if data.get("os_name") != "windows" else "linux"
        data["cpu_model"] = "Other OS CPU"
        ep.unlink()
        (ep.parent / f"{new_env_id}.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    for sp in (store_b / ".caliper" / "benchmarks" / "summaries").glob("run-*.json"):
        sdata = json.loads(sp.read_text(encoding="utf-8"))
        sdata["environment_id"] = new_env_id
        sp.write_text(json.dumps(sdata, indent=2), encoding="utf-8")

    # Ensure zero absolute paths inside metric_refs
    for sp in (store_a / ".caliper" / "benchmarks" / "summaries").glob("run-*.json"):
        summary = json.loads(sp.read_text(encoding="utf-8"))
        for ref in summary.get("metric_refs", {}).values():
            assert not str(ref).startswith("/") and "\\" not in str(ref), ref

    res = consume(store_a, store_b)
    assert res["validate"] == "pass"
    cross = res["cross_os"]
    assert isinstance(cross, dict)
    assert cross["comparability"] == "different", cross
    assert cross["verdict"] != "FAIL", cross
