"""Tests for G1 optional stdio MCP server (lazy import, validation, D-34 safety, SDK client)."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from caliper.cli import app
from caliper.cli.mcp import (
    ALL_REGISTERED_TOOLS,
    _truncate_text,
    build_mcp_server,
    validate_safe_token,
)
from caliper.config import CURRENT_CONFIG_VERSION, DEFAULT_MIGRATIONS, CaliperConfig
from caliper.models import ExitCode

runner = CliRunner()


def test_mcp_not_imported_on_cli_help() -> None:
    res = runner.invoke(app, ["--help"])
    assert res.exit_code == 0
    assert "mcp" in res.stdout
    assert "mcp" not in sys.modules


@pytest.mark.parametrize(
    "bad_token",
    [
        "",
        "../secret",
        "a/b",
        "a\\b",
        "--flag",
        "-x",
        "a" * 129,
        "has space",
    ],
)
def test_validate_safe_token_rejects_unsafe_inputs(bad_token: str) -> None:
    with pytest.raises(ValueError):
        validate_safe_token(bad_token, "id")


def test_validate_safe_token_accepts_valid_ids() -> None:
    assert validate_safe_token("bench-0123abcd") == "bench-0123abcd"
    assert validate_safe_token("production-reference") == "production-reference"
    assert validate_safe_token("latest") == "latest"


def test_no_approval_or_destructive_tools_exposed() -> None:
    forbidden = ("approve", "deny", "override", "edit_config", "delete", "prune", "baseline_create")
    for name in ALL_REGISTERED_TOOLS:
        low = name.lower()
        assert not any(tok in low for tok in forbidden), f"Forbidden MCP tool exposed: {name}"


def test_truncation_marker_emitted() -> None:
    big = json.dumps({"payload": "x" * 2000})
    out = _truncate_text(big, 128, "caliper history runs")
    assert out["truncated"] is True
    assert out["pointer"] == "caliper history runs"
    assert out["original_bytes"] > 128


def test_config_1_5_to_1_6_migration() -> None:
    assert CURRENT_CONFIG_VERSION == "1.7"
    raw = {"schema_version": "1.5", "custom": {"keep": True}}
    migrated, applied = DEFAULT_MIGRATIONS.migrate_dict(raw, CURRENT_CONFIG_VERSION)
    assert applied == ["1.5->1.6", "1.6->1.7"]
    assert migrated["custom"] == {"keep": True}
    assert migrated["mcp"]["allow_run"] is False
    assert migrated["mcp"]["allow_profile"] is False


def test_mcp_serve_exits_8_when_extra_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _raise(_root: Path, _cfg: object = None) -> object:
        raise ImportError("The optional 'mcp' extra is not installed.")

    monkeypatch.setattr("caliper.cli.mcp.build_mcp_server", _raise)
    res = runner.invoke(app, ["--project", str(tmp_path), "mcp", "serve"])
    assert res.exit_code == int(ExitCode.TOOL_UNAVAILABLE)
    assert "mcp" in res.output


def test_mcp_in_process_client_if_installed(tmp_path: Path) -> None:
    if importlib.util.find_spec("mcp") is None:
        pytest.skip("optional 'mcp' extra not installed")

    from mcp import Client

    server = build_mcp_server(tmp_path, CaliperConfig())

    async def _exercise() -> None:
        async with Client(server) as client:
            tools_res = await client.list_tools()
            names = {t.name for t in tools_res.tools}
            assert set(ALL_REGISTERED_TOOLS).issubset(names)

            status_res = await client.call_tool("caliper_status", {})
            assert not status_res.is_error

            gated_res = await client.call_tool("caliper_run_benchmark", {"name": "demo"})
            text = "".join(getattr(c, "text", "") for c in gated_res.content)
            parsed = json.loads(text)
            assert parsed["status"] == "approval_required"

    asyncio.run(_exercise())
