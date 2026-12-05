# Decisions

Status: **confirmed** (by the owner), **assumed** (taken by the agent, to confirm), **proposed**.

| # | Decision | Why | Status | Loop |
| --- | --- | --- | --- | --- |
| D-01 | MIT license, public repository `sonixz/mcp-test-server` | owner's mandate | confirmed | 001 |
| D-02 | Python 3.12+, official MCP Python SDK pinned to `mcp==2.3.0`; full tree locked with hashes | owner's mandate (pinned official SDK); 2.x serves both protocol eras | confirmed (pinning) / assumed (version) | 001 |
| D-03 | Bind fixed to `127.0.0.1`, no `--host` option | owner: bind strictly 127.0.0.1 | confirmed | 001 |
| D-04 | Stateless Streamable HTTP with JSON answers | no session to lose on restart; tunnel-client probes with `initialize` (MCP Tunnel Manager research), which a stateless server answers | assumed | 001 |
| D-05 | Default port `8711`, `--port` / `MCP_TEST_SERVER_PORT` | avoids common development ports (8000, 8080: tunnel-client's default health port) and ports used by other local tools | assumed | 001 |
| D-06 | `GET /mcp` answers 405 | a stateless server has no standalone stream; an empty SSE stream looked like a hang and like a test | assumed | 001 |
| D-07 | `/healthz` liveness route, documented as "not an MCP test" | gives tunnel tooling a cheap listener check while keeping MCP checks explicit | assumed | 001 |
| D-08 | `ping` takes an optional `correlation_id`; every call logs one line with its ids, never the echo text | lets a ChatGPT answer be matched with the local log | assumed | 001 |
| D-09 | Tunnel connection documented as `--mcp.server-url http://127.0.0.1:8711/mcp`; no stdio mode | the mandate asks for Streamable HTTP; tunnel-client supports it (research) | proposed, not E2E validated | 001 |
| D-10 | No Docker, no PyPI in Loop 001 | owner: PyPI not required; keep it minimal | assumed | 001 |
