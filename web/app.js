(function () {
  const badge = document.getElementById("wasmStatus");
  const term = document.getElementById("terminalOut");
  const rpcBadge = document.getElementById("rpcBadge");
  const rpcEl = document.getElementById("rpcInput");

  const presets = {
    discover: {
      jsonrpc: "2.0",
      id: 1,
      method: "server/discover",
      params: {}
    },
    tools: {
      jsonrpc: "2.0",
      id: 2,
      method: "tools/list",
      params: {}
    },
    "call-cap": {
      jsonrpc: "2.0",
      id: 3,
      method: "tools/call",
      params: {
        name: "estimate_capacity",
        arguments: { target_qps: 1500, p95_latency_ms: 20, headroom_factor: 1.5 },
        _meta: { protocolVersion: "2026-07-28" }
      }
    },
    "call-err": {
      jsonrpc: "2.0",
      id: 4,
      method: "tools/call",
      params: {
        name: "estimate_capacity",
        arguments: { target_qps: "wrong-type" }
      }
    },
    res: {
      jsonrpc: "2.0",
      id: 5,
      method: "resources/read",
      params: { uri: "jmj://adr/polyglot-runtimes" }
    },
    prompt: {
      jsonrpc: "2.0",
      id: 6,
      method: "prompts/get",
      params: {
        name: "incident_postmortem",
        arguments: { service: "net-load-balancer", symptom: "upstream circuit trip" }
      }
    }
  };

  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = presets[btn.dataset.preset];
      if (!p) return;
      rpcEl.value = JSON.stringify(p, null, 2);
      sendRpc();
    });
  });

  document.getElementById("sendBtn").addEventListener("click", sendRpc);

  function sendRpc() {
    if (typeof window.jmjDemoDispatch !== "function") return;
    const res = JSON.parse(window.jmjDemoDispatch(JSON.stringify({
      rpc_payload: rpcEl.value
    })));
    rpcBadge.textContent = res.is_notification ? "202 Notification" : "200 JSON-RPC";
    term.textContent = res.response_pretty;
  }

  async function bootPyodide() {
    try {
      const pyodide = await loadPyodide();
      const sources = await (await fetch("./py_sources.json")).json();
      for (const [relPath, code] of Object.entries(sources)) {
        const parts = relPath.split("/");
        let dir = "";
        for (let i = 0; i < parts.length - 1; i++) {
          dir = dir ? (dir + "/" + parts[i]) : parts[i];
          try { pyodide.FS.mkdir(dir); } catch (_) {}
        }
        pyodide.FS.writeFile(relPath, code);
      }
      pyodide.runPython(`
import sys
if "." not in sys.path:
    sys.path.insert(0, ".")
from ai_mcp_server.demo import DemoEngine
_jmj_mcp = DemoEngine()
def _jmj_dispatch(raw: str) -> str:
    return _jmj_mcp.dispatch_json(raw)
`);
      const fn = pyodide.globals.get("_jmj_dispatch");
      window.jmjDemoDispatch = (s) => fn(s);
      badge.textContent = "Pyodide Python WASM Active";
      badge.classList.add("ready");
      sendRpc();
    } catch (err) {
      badge.textContent = "Pyodide Boot Error";
      term.textContent = "Failed to initialize Pyodide: " + err.message;
    }
  }

  bootPyodide();
})();
