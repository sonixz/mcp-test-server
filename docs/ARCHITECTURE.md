# Architecture

*Scope: `src/mcp_test_server/`. Last reviewed: 2026-12-05 (Loop 001).*

```mermaid
flowchart LR
  subgraph machine["One machine (Linux, WSL or Windows)"]
    client["MCP client<br/>smoke test · tunnel client · inspector"]
    subgraph proc["mcp-test-server process"]
      guard["NoStandaloneStream<br/>GET /mcp → 405"]
      sec["SDK transport security<br/>Host / Origin = localhost"]
      sdk["MCPServer (mcp 2.3.0)<br/>stateless Streamable HTTP"]
      tools["ping · echo · status · diagnostics"]
      health["/healthz"]
    end
  end
  client -- "POST /mcp on 127.0.0.1:PORT" --> guard --> sec --> sdk --> tools
  client -. "GET /healthz (liveness only)" .-> health
```

A client on the same machine POSTs JSON-RPC to `127.0.0.1:PORT/mcp`. A small ASGI wrapper answers
`GET /mcp` with 405 (a stateless server has no stream to offer). The SDK's transport security
refuses a foreign `Host` (421) or `Origin` (403). The SDK then serves the request without a
session and answers in JSON. The four tools only read process-local counters and the clock.

| File | Role |
| --- | --- |
| `__init__.py` | version, name, fixed host `127.0.0.1`, default port `8711`, path `/mcp` |
| `server.py` | `build_server` (tools, `/healthz`), `build_app` (stateless JSON app + 405 wrapper), `Stats` |
| `cli.py` | `serve` (port check, uvicorn on `127.0.0.1`), `smoke`, port parsing |
| `smoke.py` | the MCP smoke test: official client, both protocol eras, PASS/FAIL lines |

## Trust boundary

Everything runs inside one machine. The listener is bound to the loopback interface, so nothing
outside the machine can connect. A tunnel client, when used, is another local process that connects
*out* to its provider and forwards calls to this server over loopback; its security is the tunnel's,
not this server's.

## What it deliberately does not do

No authentication, no sessions, no resources or prompts, no file access, no outbound calls, no
environment or header reflection, no `--host` option.
