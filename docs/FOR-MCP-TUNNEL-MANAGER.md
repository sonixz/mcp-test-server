# For agents working on MCP Tunnel Manager

This repository is a test target you can start, stop and break on purpose. It is independent:
nothing here imports MCP Tunnel Manager, and nothing should be copied back without a reason.

## Contract

| Item | Value |
| --- | --- |
| MCP URL | `http://127.0.0.1:<port>/mcp` (default port `8711`; `--port` or `MCP_TEST_SERVER_PORT`) |
| Transport | Streamable HTTP, stateless (no `Mcp-Session-Id`), JSON answers |
| Protocol eras | 2025 `initialize` handshake (answered with the client's version, e.g. `2025-11-25`) and `2026-07-28` (`server/discover`) |
| Bind | `127.0.0.1` only; no option to change it |
| Auth | none |
| Liveness | `GET /healthz` → `200 {"status":"ok",...}` (HTTP only, not MCP) |
| `GET /mcp` | `405`, `Allow: POST` |
| Foreign `Host` / `Origin` | `421` / `403` |
| Tools | `ping`, `echo`, `status`, `diagnostics`; all `readOnlyHint: true`, `openWorldHint: false` |
| Exit codes | `0` stopped normally; `2` port already in use |
| Background | `scripts/background.sh start\|status\|stop [PORT]` (tmux socket `mcp-test-server`, session `mcp-test-server-PORT`, PID/log in `~/.local/state/mcp-test-server/`) |
| Smoke | `mcp-test-server smoke [--port N] [--mode both\|legacy\|modern] [--correlation-id ID]` → exit `0` and last line `RESULT ok` |

## Expected tool outputs (structured content)

```json
// ping {"correlation_id": "e2e-01"}
{"pong": true, "call_id": "<32 hex>", "correlation_id": "e2e-01", "timestamp": "2026-12-05T14:23:15.236Z", "server": "mcp-test-server"}

// echo {"text": "hi"}
{"text": "hi", "length": 2}

// status {}
{"server": "mcp-test-server", "version": "0.1.0", "ready": true, "uptime_seconds": 4.529, "started_at": "…Z"}

// diagnostics {}
{"request_id": "<32 hex>", "timestamp": "…Z", "scope": "application",
 "note": "Application diagnostics only. …",
 "server": {"name": "mcp-test-server", "version": "0.1.0"},
 "runtime": {"python": "3.12.x", "mcp_sdk": "2.3.0"},
 "transport": {"kind": "streamable-http", "bind": "127.0.0.1:8711", "path": "/mcp", "stateless": true, "protocol_version": "2025-11-25"},
 "uptime_seconds": 12.3, "tool_calls": {"ping": 1, "echo": 0, "status": 0, "diagnostics": 1}}
```

Errors are tool errors (`isError: true`), not protocol errors: `echo` over 1,000 characters or
without `text`; `ping` with a `correlation_id` outside `^[A-Za-z0-9._:-]{1,64}$`.

## Log lines to match

One line per call on stderr, never with the echo text:

```text
… INFO mcp_test_server tool=ping call_id=<id> correlation_id=<id or ->
… INFO mcp_test_server tool=echo length=<n>
… INFO mcp_test_server tool=status
… INFO mcp_test_server tool=diagnostics request_id=<id>
```

A correlation id sent through ChatGPT and found in this log is the end-to-end proof.

## Failure scenarios you can produce

| Scenario | How | What a tunnel client should show (expected, not verified here) |
| --- | --- | --- |
| Local MCP down | do not start the server, or Ctrl-C it | `initialize` connection refused; tunnel not ready: *MCP down*, not *tunnel down* |
| Port taken | start a second copy on the same port | the second copy exits `2` with "already in use"; the first keeps serving |
| Wrong path | point the tunnel at `/` instead of `/mcp` | HTTP 404 on POST |
| Restart | Ctrl-C and start again | uptime resets; no session to lose (stateless) |

## Screenshots to produce for a release or a how-to

S1–S7 as listed in [E2E-CHATGPT.md](E2E-CHATGPT.md): smoke output, server log with correlation id,
tunnel ready, tunnel with MCP down (optional), ChatGPT tool list, ChatGPT answer with ids, matching
log lines. Hide keys, profiles and anything identifying.

## Rules

- Start your own copy on your own port; never stop or reuse a tunnel or server already running for
  something else.
- This server never needs a key. If a step asks for one, it is the tunnel's, and the person enters it.
