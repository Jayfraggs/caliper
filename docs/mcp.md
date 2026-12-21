# Caliper MCP Server (`caliper mcp serve`)

Optional stdio Model Context Protocol (MCP) server for coding agents, built on the official **MCP Python SDK v2** (`mcp>=2.0.0`, latest `2.4.0` on PyPI, docs: https://py.sdk.modelcontextprotocol.io/).

## Installation & Start

```bash
pip install "caliper-perf[mcp]"
caliper --project /path/to/repo mcp serve
```

Without the `[mcp]` extra, `caliper mcp serve` exits `8` (`TOOL_UNAVAILABLE`) with an install hint. Importing `caliper` or running other CLI commands never imports `mcp`.

## Security & Approval Model (D-34)

- **Transport:** `stdio` only (no network listener).
- **Project binding:** bound to `--project PATH` at startup; tool calls cannot override the project path.
- **No approval tools:** Caliper exposes **no** tool to approve, deny, override approvals, or edit config, budgets, baselines, or history.
- **Execution gating:** `caliper_run_benchmark` and `caliper_profile` are disabled by default (`mcp.allow_run: false`, `mcp.allow_profile: false`) and return a structured `approval_required` payload with the exact human CLI command.
- **Input validation & truncation:** tokens reject `..`, `/`, `\`, leading `-`, and strings > 128 chars. Responses exceeding `mcp.max_output_bytes` return a truncation marker and CLI pointer.

## Tools

- **Read-only:** `caliper_status`, `caliper_inspect`, `caliper_list_benchmarks`, `caliper_list_runs`, `caliper_show_run`, `caliper_compare`, `caliper_regression`, `caliper_history`, `caliper_report`, `caliper_validate`, `caliper_doctor`.
- **Execution (gated):** `caliper_run_benchmark`, `caliper_profile`.
- **Experiment lifecycle (no approve/deny):** `caliper_experiment_start`, `caliper_experiment_status`, `caliper_experiment_hypothesis`, `caliper_experiment_propose`, `caliper_experiment_record_change`, `caliper_experiment_check`, `caliper_experiment_candidate`, `caliper_experiment_compare`, `caliper_experiment_decide`, `caliper_experiment_abort`.

## Resources (read-only)

- `caliper://status`
- `caliper://baselines`
- `caliper://budgets`
- `caliper://compatibility`

## Client Configuration Snippets (`Documented`)

> All client snippets below are **Documented** (derived from official host docs, not live-verified in this session).

### Claude Code (`Documented`)

```bash
claude mcp add caliper -- caliper --project /abs/path/to/repo mcp serve
```

### OpenAI Codex (`Documented`, `~/.codex/config.toml`)

```toml
[mcp_servers.caliper]
command = "caliper"
args = ["--project", "/abs/path/to/repo", "mcp", "serve"]
```

### Gemini CLI (`Documented`, `.gemini/settings.json` or `~/.gemini/settings.json`)

```json
{
  "mcpServers": {
    "caliper": {
      "command": "caliper",
      "args": ["--project", "/abs/path/to/repo", "mcp", "serve"]
    }
  }
}
```

### Google Antigravity (`Documented`)

```json
{
  "mcpServers": {
    "caliper": {
      "command": "caliper",
      "args": ["--project", "/abs/path/to/repo", "mcp", "serve"]
    }
  }
}
```

### Generic stdio MCP Client (`Documented`)

```json
{
  "command": "caliper",
  "args": ["--project", "/abs/path/to/repo", "mcp", "serve"]
}
```
