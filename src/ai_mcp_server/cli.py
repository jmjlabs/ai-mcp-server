"""Stdio and Streamable HTTP JSON-RPC 2.0 server CLI for ai-mcp-server."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys

from ai_mcp_server.demo import run_cli_demo
from ai_mcp_server.server import McpServer


def serve_stdio(server: McpServer) -> int:
    for line in sys.stdin:
        stripped = line.strip()
        if not stripped:
            continue
        reply = server.handle_raw_json(stripped)
        if reply is not None:
            sys.stdout.write(reply + "\n")
            sys.stdout.flush()
    return 0


def serve_http(server: McpServer, host: str, port: int) -> int:
    class McpHttpHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            if self.path != "/mcp":
                self.send_error(404, "POST /mcp required")
                return
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length).decode("utf-8", errors="replace")
            reply = server.handle_raw_json(body)
            if reply is None:
                self.send_response(202)
                self.end_headers()
                return
            raw_out = reply.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw_out)))
            self.end_headers()
            self.wfile.write(raw_out)

        def log_message(self, fmt: str, *args: object) -> None:
            return

    httpd = ThreadingHTTPServer((host, port), McpHttpHandler)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ai-mcp-server",
        description="Model Context Protocol (MCP) JSON-RPC 2.0 server.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run self-contained MCP discovery, tool, and resource demo.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default="stdio",
        help="MCP wire transport (stdio newline JSON-RPC or http POST /mcp).",
    )
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address.")
    parser.add_argument("--port", type=int, default=8765, help="HTTP bind port.")
    args = parser.parse_args(argv)

    if args.demo:
        sys.stdout.write(run_cli_demo() + "\n")
        return 0

    server = McpServer()
    if args.transport == "http":
        return serve_http(server, args.host, args.port)
    return serve_stdio(server)


if __name__ == "__main__":
    raise SystemExit(main())
