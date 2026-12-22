# ai-mcp-server

Zero-dependency Model Context Protocol (`MCP`) JSON-RPC 2.0 server in Python (`uv`) supporting both stateless `2026-07-28` (`server/discover` + `_meta`) and session-initialized `2025-11-25` (`initialize`) clients over `stdio` and Streamable HTTP (`POST /mcp`) with JSON-Schema tool validation, URI-templated resources, prompt templates, and a Pyodide WebAssembly inspector.

## System Intention & Functional Specification

`ai-mcp-server` exposes deterministic engineering context, operational calculators, and architecture records to LLM hosts without requiring external SDK dependencies:

- **Dual-Version MCP Lifecycle Compatibility:** Supports stateless capability discovery via `server/discover` (`protocolVersion: "2026-07-28"`) alongside backwards-compatible `initialize` + `notifications/initialized` (`"2025-11-25"`) handshakes and `ping` liveness probes.
- **JSON-Schema Validated Tools (`tools/list`, `tools/call`):** Validates tool call `arguments` recursively against each tool's `inputSchema` (`type`, `required`, `properties`, `enum`, `minimum`, `items`), returning MCP `isError: true` diagnostic content blocks on schema violations rather than crashing the JSON-RPC stream.
- **Static & URI-Templated Resources (`resources/list`, `resources/templates/list`, `resources/read`):** Serves JSON catalog metadata (`jmj://catalog/summary`) and dynamic Markdown Architecture Decision Records via RFC 6570 URI templates (`jmj://adr/{slug}`).
- **Reusable Prompt Templates (`prompts/list`, `prompts/get`):** Renders required-argument-checked prompt workflows (`incident_postmortem`) over both newline-delimited `stdio` and `ThreadingHTTPServer` (`POST /mcp`, returning HTTP `202` on notifications and `200` on RPC responses).

## Architecture & Data Flow

```text
  MCP Host / Agent (stdio lines or HTTP POST /mcp)
                         |
                         v
 +----------------------------------------------------------+
 |                      ai-mcp-server                       |
 |                                                          |
 |  +----------------------+    +------------------------+  |
 |  | JSON-RPC 2.0 Framer  |--->| Capability Dispatcher  |  |
 |  | - Notification Gate  |    | - server/discover 2026 |  |
 |  | - -32700..-32602 Errs|    | - initialize 2025      |  |
 |  +----------------------+    +-----------+------------+  |
 |                                          |               |
 |                +-------------------------+---------+     |
 |                |                         |         |     |
 |                v                         v         v     |
 |      +------------------+      +-------------+  +------+ |
 |      | Schema-Validated |      | URI & ADR   |  |Prompt| |
 |      | Tools Registry   |      | Resources   |  |Engine| |
 |      +------------------+      +-------------+  +------+ |
 +----------------------------------------------------------+
```

## Module Responsibilities

| Module / File | Responsibility |
| :--- | :--- |
| `src/ai_mcp_server/schema.py` | Recursive zero-dependency JSON-Schema type/required/enum/range validator for tool arguments. |
| `src/ai_mcp_server/server.py` | `McpServer` JSON-RPC 2.0 router, `server/discover` & `initialize` handlers, and built-in SRE tools/resources/prompts. |
| `src/ai_mcp_server/demo.py` | Interactive JSON-RPC 2.0 inspector bridge shared by `--demo` CLI mode and Pyodide. |
| `src/ai_mcp_server/cli.py` | `stdio` line server, `ThreadingHTTPServer` (`POST /mcp`) daemon, and `--demo` runner. |
| `scripts/bundle_pyodide.py` | Bundles `src/ai_mcp_server/*.py` into `dist/py_sources.json` for GitHub Pages. |
| `tests/test_mcp_server.py` | `pytest` verification covering both MCP versions, notification silence, schema errors, URI templates, and error codes. |

## Design Decisions & Trade-offs

- **Tool Execution Errors (`isError: true`) vs. Protocol Errors (`-32602`):** When an LLM hallucinates an invalid tool parameter type, returning an MCP tool result with `"isError": true` lets the model self-correct on the next reasoning turn, whereas unknown tool names or missing URI resources emit JSON-RPC `-32602 Invalid Params`.
- **Bool-vs-Int Disambiguation in Python Schema Validation:** In Python, `isinstance(True, int)` evaluates to `True` because `bool` subclasses `int`; explicitly rejecting `isinstance(instance, bool)` on `"integer"` and `"number"` properties prevents booleans from masquerading as numeric QPS or latency arguments.

## Time & Space Complexity

*Note: Complexity reflects JSON-RPC payload byte size $B$, tool argument tree size $A$, and registered primitive count $P$.*

| Operation | Time Complexity | Space Complexity |
| :--- | :--- | :--- |
| JSON-RPC Parse & Method Route | $O(B)$ | $O(B)$ |
| Recursive JSON-Schema Check | $O(A)$ | $O(D)$ schema nesting depth $D$ |
| `tools/list` / `resources/list` | $O(P)$ | $O(P)$ descriptor list |

## Edge Cases Handled

- **Notification Silence Invariant:** Inbound JSON-RPC 2.0 frames lacking an `"id"` key (such as `notifications/initialized` or `notifications/cancelled`) do not emit a reply line on `stdio` and return `202 Accepted` with an empty body over HTTP.
- **Malformed JSON Framing:** Catches `JSONDecodeError` cleanly and emits `-32700 Parse error` with `"id": null` without terminating the server loop.

## Usage & Verification Commands

```bash
# Run Ruff lint + format check (<= 88 cols) and pytest suite via uv
make lint
make test

# Run self-contained CLI MCP discovery, tool & resource walkthrough
make demo

# Build static GitHub Pages Pyodide WASM inspector (./dist)
make build-pages

# Launch MCP server over stdio (for Claude Desktop / Cursor) or HTTP (:8765/mcp)
uv run ai-mcp-server --transport stdio
uv run ai-mcp-server --transport http --port 8765
```

## Key Engineering Learnings

- **Bridging Stateless and Stateful MCP Clients:** Supporting `server/discover` alongside `initialize` without enforcing mandatory pre-request session state allows modern stateless HTTP gateways and traditional persistent `stdio` IDE hosts to query the exact same server instance seamlessly.
- **Unbuffered `stdout.flush()` on `stdio` Transport:** Standard C/Python block-buffering on non-TTY pipes stalls parent MCP hosts waiting for a single line response unless `sys.stdout.flush()` is invoked immediately after every newline-delimited frame.
