"""JSON-RPC 2.0 MCP server supporting stateless discover & classic initialize."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ai_mcp_server.schema import validate_json_schema

ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_METHOD_NOT_FOUND = -32601
ERR_INVALID_PARAMS = -32602


@dataclass(frozen=True)
class McpTool:
    """Registered MCP callable tool with JSON-Schema input specification."""

    name: str
    description: str
    input_schema: dict[str, Any]
    handler: Callable[[dict[str, Any]], str]


@dataclass(frozen=True)
class McpResource:
    """Static MCP resource identified by URI."""

    uri: str
    name: str
    description: str
    mime_type: str
    reader: Callable[[], str]


@dataclass(frozen=True)
class McpPrompt:
    """Parameterized MCP prompt template."""

    name: str
    description: str
    arguments: list[dict[str, Any]]
    renderer: Callable[[dict[str, str]], list[dict[str, Any]]]


class McpServer:
    """Zero-dependency Model Context Protocol server (2026-07-28 & 2025-11-25)."""

    PROTOCOL_VERSION = "2026-07-28"
    LEGACY_PROTOCOL_VERSION = "2025-11-25"

    def __init__(
        self,
        name: str = "jmjlabs-mcp-systems",
        version: str = "1.0.0",
    ) -> None:
        self.name = name
        self.version = version
        self._tools: dict[str, McpTool] = {}
        self._resources: dict[str, McpResource] = {}
        self._prompts: dict[str, McpPrompt] = {}
        self._adrs: dict[str, str] = {
            "editorial-palette": (
                "# ADR-001: Editorial Palette\n"
                "Warm paper (#FAF9F6), matte charcoal (#111312), emerald (#1B634B)."
            ),
            "polyglot-runtimes": (
                "# ADR-002: Polyglot Stack\n"
                "Rust 2024 CLI, Java 25 AST/Storage, Go 1.27 Net, Python uv AI."
            ),
            "wasm-playgrounds": (
                "# ADR-003: Static Browser Demos\n"
                "Compile Go/Rust to WASM, Java via TeaVM, and Python via Pyodide."
            ),
        }
        self._install_defaults()

    def register_tool(self, tool: McpTool) -> None:
        self._tools[tool.name] = tool

    def register_resource(self, res: McpResource) -> None:
        self._resources[res.uri] = res

    def register_prompt(self, prompt: McpPrompt) -> None:
        self._prompts[prompt.name] = prompt

    def handle_raw_json(self, raw_line: str) -> str | None:
        """Process one JSON-RPC 2.0 message string; return None for notifications."""
        try:
            msg = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            err = self._err_envelope(None, ERR_PARSE, f"Parse error: {exc}")
            return json.dumps(err)

        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            req_id = msg.get("id") if isinstance(msg, dict) else None
            err = self._err_envelope(req_id, ERR_INVALID_REQUEST, "Invalid JSON-RPC")
            return json.dumps(err)

        method = msg.get("method")
        has_id = "id" in msg
        req_id = msg.get("id")
        params = msg.get("params") or {}
        if not isinstance(method, str) or not isinstance(params, dict):
            err = self._err_envelope(req_id, ERR_INVALID_REQUEST, "Invalid params")
            return json.dumps(err)

        if not has_id:
            return None

        try:
            result = self._dispatch(method, params)
            return json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result})
        except KeyError as exc:
            err = self._err_envelope(req_id, ERR_METHOD_NOT_FOUND, str(exc))
            return json.dumps(err)
        except ValueError as exc:
            err = self._err_envelope(req_id, ERR_INVALID_PARAMS, str(exc))
            return json.dumps(err)

    def _dispatch(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        capabilities = {
            "tools": {"listChanged": False},
            "resources": {"subscribe": False, "listChanged": False},
            "prompts": {"listChanged": False},
        }
        server_info = {"name": self.name, "version": self.version}

        if method == "server/discover":
            return {
                "protocolVersion": self.PROTOCOL_VERSION,
                "supportedVersions": [
                    self.PROTOCOL_VERSION,
                    self.LEGACY_PROTOCOL_VERSION,
                ],
                "capabilities": capabilities,
                "serverInfo": server_info,
            }

        if method == "initialize":
            raw_ver = params.get("protocolVersion", self.LEGACY_PROTOCOL_VERSION)
            client_ver = str(raw_ver)
            supported = {self.PROTOCOL_VERSION, self.LEGACY_PROTOCOL_VERSION}
            chosen = client_ver if client_ver in supported else self.PROTOCOL_VERSION
            return {
                "protocolVersion": chosen,
                "capabilities": capabilities,
                "serverInfo": server_info,
            }

        if method == "ping":
            return {}

        if method == "tools/list":
            return {
                "tools": [
                    {
                        "name": t.name,
                        "description": t.description,
                        "inputSchema": t.input_schema,
                    }
                    for t in self._tools.values()
                ],
            }

        if method == "tools/call":
            t_name = str(params.get("name", ""))
            tool = self._tools.get(t_name)
            if tool is None:
                raise ValueError(f"Unknown MCP tool {t_name}")
            arguments = params.get("arguments") or {}
            if not isinstance(arguments, dict):
                raise ValueError("Tool arguments must be a JSON object")
            try:
                validate_json_schema(arguments, tool.input_schema)
                text_out = tool.handler(arguments)
                return {
                    "content": [{"type": "text", "text": text_out}],
                    "isError": False,
                }
            except ValueError as exc:
                return {
                    "content": [{"type": "text", "text": f"Validation error: {exc}"}],
                    "isError": True,
                }

        if method == "resources/list":
            return {
                "resources": [
                    {
                        "uri": r.uri,
                        "name": r.name,
                        "description": r.description,
                        "mimeType": r.mime_type,
                    }
                    for r in self._resources.values()
                ],
            }

        if method == "resources/templates/list":
            return {
                "resourceTemplates": [
                    {
                        "uriTemplate": "jmj://adr/{slug}",
                        "name": "Architecture Decision Record",
                        "description": "Read an ADR markdown document by slug.",
                        "mimeType": "text/markdown",
                    },
                ],
            }

        if method == "resources/read":
            uri = str(params.get("uri", ""))
            if uri in self._resources:
                res = self._resources[uri]
                return {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": res.mime_type,
                            "text": res.reader(),
                        },
                    ],
                }
            m_adr = re.fullmatch(r"jmj://adr/([a-z0-9-]+)", uri)
            if m_adr and m_adr.group(1) in self._adrs:
                slug = m_adr.group(1)
                return {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "text/markdown",
                            "text": self._adrs[slug],
                        },
                    ],
                }
            raise ValueError(f"Resource URI not found: {uri}")

        if method == "prompts/list":
            return {
                "prompts": [
                    {
                        "name": p.name,
                        "description": p.description,
                        "arguments": p.arguments,
                    }
                    for p in self._prompts.values()
                ],
            }

        if method == "prompts/get":
            p_name = str(params.get("name", ""))
            prompt = self._prompts.get(p_name)
            if prompt is None:
                raise ValueError(f"Unknown MCP prompt {p_name}")
            raw_args = params.get("arguments") or {}
            str_args = {str(k): str(v) for k, v in raw_args.items()}
            for arg_spec in prompt.arguments:
                req_name = str(arg_spec["name"])
                if arg_spec.get("required") and req_name not in str_args:
                    raise ValueError(f"Missing required prompt arg {req_name}")
            return {
                "description": prompt.description,
                "messages": prompt.renderer(str_args),
            }

        raise KeyError(f"Method not found: {method}")

    def _install_defaults(self) -> None:
        log_tool = McpTool(
            name="analyze_log_window",
            description="Count ERROR/WARN severities in structured log lines.",
            input_schema={
                "type": "object",
                "properties": {
                    "log_text": {"type": "string"},
                    "service": {"type": "string"},
                },
                "required": ["log_text"],
            },
            handler=self._tool_analyze_logs,
        )
        cap_tool = McpTool(
            name="estimate_capacity",
            description="Estimate QPS worker concurrency using Little's Law.",
            input_schema={
                "type": "object",
                "properties": {
                    "target_qps": {"type": "number"},
                    "p95_latency_ms": {"type": "number"},
                    "headroom_factor": {"type": "number"},
                },
                "required": ["target_qps", "p95_latency_ms"],
            },
            handler=self._tool_capacity,
        )
        self.register_tool(log_tool)
        self.register_tool(cap_tool)

        summary_res = McpResource(
            uri="jmj://catalog/summary",
            name="Systems Catalog Summary",
            description="Overview of @jmjlabs 109 polyglot repositories.",
            mime_type="application/json",
            reader=self._read_catalog_summary,
        )
        self.register_resource(summary_res)

        postmortem_prompt = McpPrompt(
            name="incident_postmortem",
            description="Generate a blameless systems postmortem outline.",
            arguments=[
                {"name": "service", "required": True},
                {"name": "symptom", "required": True},
            ],
            renderer=self._render_postmortem,
        )
        self.register_prompt(postmortem_prompt)

    def _read_catalog_summary(self) -> str:
        data = {
            "owner": "Jinto Josan",
            "org": "jmjlabs",
            "total_repositories": 109,
            "adr_slugs": sorted(self._adrs.keys()),
        }
        return json.dumps(data, indent=2)

    @staticmethod
    def _render_postmortem(args: dict[str, str]) -> list[dict[str, Any]]:
        svc = args["service"]
        sym = args["symptom"]
        body = (
            f"Draft a blameless SRE postmortem for service {svc} "
            f"experiencing {sym}. Include root cause and action items."
        )
        return [{"role": "user", "content": {"type": "text", "text": body}}]

    @staticmethod
    def _tool_analyze_logs(args: dict[str, Any]) -> str:
        lines = [ln for ln in str(args["log_text"]).splitlines() if ln.strip()]
        errors = sum(1 for ln in lines if "ERROR" in ln.upper())
        warns = sum(1 for ln in lines if "WARN" in ln.upper())
        res = {
            "service": args.get("service", "default"),
            "total_lines": len(lines),
            "error_count": errors,
            "warn_count": warns,
            "healthy": errors == 0,
        }
        return json.dumps(res)

    @staticmethod
    def _tool_capacity(args: dict[str, Any]) -> str:
        qps = float(args["target_qps"])
        lat_sec = float(args["p95_latency_ms"]) / 1000.0
        headroom = float(args.get("headroom_factor", 1.5))
        littles_concurrency = qps * lat_sec
        recommended = max(1, round(littles_concurrency * headroom))
        res = {
            "in_flight_littles_law": round(littles_concurrency, 2),
            "recommended_workers": recommended,
        }
        return json.dumps(res)

    @staticmethod
    def _err_envelope(req_id: Any, code: int, msg: str) -> dict[str, Any]:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": code, "message": msg},
        }
