"""Tests for MCP stateless discover, legacy initialize, tools, resources, prompts."""

from __future__ import annotations

import json
from typing import Any

from ai_mcp_server.cli import main
from ai_mcp_server.demo import DemoEngine, run_cli_demo
from ai_mcp_server.server import ERR_INVALID_PARAMS, ERR_METHOD_NOT_FOUND, McpServer


def _rpc(
    srv: McpServer,
    method: str,
    params: dict[str, Any] | None = None,
    req_id: int = 1,
) -> dict[str, Any]:
    msg = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    reply = srv.handle_raw_json(json.dumps(msg))
    assert reply is not None
    return json.loads(reply)


def test_stateless_discover_and_legacy_initialize_handshake() -> None:
    srv = McpServer()
    disc = _rpc(srv, "server/discover")
    assert disc["result"]["protocolVersion"] == "2026-07-28"
    assert "2025-11-25" in disc["result"]["supportedVersions"]

    init = _rpc(srv, "initialize", {"protocolVersion": "2025-11-25"})
    assert init["result"]["protocolVersion"] == "2025-11-25"

    notif = json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert srv.handle_raw_json(notif) is None


def test_tools_schema_validation_and_execution() -> None:
    srv = McpServer()
    tools = _rpc(srv, "tools/list")["result"]["tools"]
    assert len(tools) >= 2

    log_params = {
        "name": "analyze_log_window",
        "arguments": {
            "service": "gateway",
            "log_text": "INFO boot\nWARN retry\nERROR timeout",
        },
    }
    ok_call = _rpc(srv, "tools/call", log_params)
    assert ok_call["result"]["isError"] is False
    parsed_out = json.loads(ok_call["result"]["content"][0]["text"])
    assert parsed_out["error_count"] == 1
    assert parsed_out["warn_count"] == 1

    bad_params = {
        "name": "estimate_capacity",
        "arguments": {"target_qps": "not-a-number", "p95_latency_ms": 10},
    }
    bad_schema = _rpc(srv, "tools/call", bad_params)
    assert bad_schema["result"]["isError"] is True


def test_resources_templates_prompts_and_error_codes() -> None:
    srv = McpServer()
    cat = _rpc(srv, "resources/read", {"uri": "jmj://catalog/summary"})
    assert "109" in cat["result"]["contents"][0]["text"]

    adr = _rpc(srv, "resources/read", {"uri": "jmj://adr/editorial-palette"})
    assert "#FAF9F6" in adr["result"]["contents"][0]["text"]

    missing = _rpc(srv, "resources/read", {"uri": "jmj://adr/unknown"})
    assert missing["error"]["code"] == ERR_INVALID_PARAMS

    p_args = {
        "name": "incident_postmortem",
        "arguments": {"service": "net-dns", "symptom": "NXDOMAIN spike"},
    }
    prompt = _rpc(srv, "prompts/get", p_args)
    assert "net-dns" in prompt["result"]["messages"][0]["content"]["text"]

    unknown_method = _rpc(srv, "nonexistent/method")
    assert unknown_method["error"]["code"] == ERR_METHOD_NOT_FOUND


def test_demo_bridge_and_cli() -> None:
    demo = DemoEngine()
    ping_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "ping"})
    raw = demo.dispatch_json(json.dumps({"rpc_payload": ping_req}))
    assert json.loads(raw)["ok"] is True
    assert "server/discover" in run_cli_demo()
    assert main(["--demo"]) == 0
