"""Shared demo dispatcher for CLI --demo and Pyodide MCP Inspector UI."""

from __future__ import annotations

import json

from ai_mcp_server.server import McpServer


class DemoEngine:
    """Interactive JSON-RPC 2.0 MCP Inspector bridge."""

    def __init__(self) -> None:
        self._server = McpServer()

    def dispatch_json(self, request_json: str) -> str:
        outer = json.loads(request_json or "{}")
        rpc_raw = str(outer.get("rpc_payload", "")).strip()
        reply_raw = self._server.handle_raw_json(rpc_raw)
        pretty_reply = (
            "(notification accepted — no JSON-RPC response frame)"
            if reply_raw is None
            else json.dumps(json.loads(reply_raw), indent=2)
        )
        res = {
            "ok": True,
            "is_notification": reply_raw is None,
            "response_pretty": pretty_reply,
        }
        return json.dumps(res)


def run_cli_demo() -> str:
    srv = McpServer()
    requests = [
        (
            "1. Stateless MCP 2026-07-28 Discovery (server/discover)",
            {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {}},
        ),
        (
            "2. Validated Tool Call (estimate_capacity via Little's Law)",
            {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {
                    "name": "estimate_capacity",
                    "arguments": {
                        "target_qps": 1200,
                        "p95_latency_ms": 25,
                        "headroom_factor": 1.4,
                    },
                    "_meta": {"protocolVersion": "2026-07-28"},
                },
            },
        ),
        (
            "3. URI-Templated Resource Read (jmj://adr/wasm-playgrounds)",
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "resources/read",
                "params": {"uri": "jmj://adr/wasm-playgrounds"},
            },
        ),
    ]
    banner = "=== ai-mcp-server Model Context Protocol JSON-RPC 2.0 Demo ==="
    out = [banner, ""]
    for title, payload in requests:
        raw_req = json.dumps(payload)
        raw_res = srv.handle_raw_json(raw_req) or ""
        out.append(f"--- {title} ---")
        out.append(f">> {raw_req}")
        out.append(f"<< {json.dumps(json.loads(raw_res), indent=2)}")
        out.append("")
    return "\n".join(out)
