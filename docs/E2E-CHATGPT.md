# End to end: MCP Tunnel Manager → OpenAI tunnel → ChatGPT

> **NOT YET E2E VALIDATED.** As of 2026-12-05 only Step 1 has been run (evidence:
> [devlog/loop-001a.html](../devlog/loop-001a.html)). Steps 2 to 4 need the
> owner's OpenAI account and keys and a real test. Facts about OpenAI's tunnel client are quoted
> from the MCP Tunnel Manager project's research notes and OpenAI's public documentation, and are
> marked as such; nothing here invents an OpenAI screen, URL, field name or token. When OpenAI's
> current documentation disagrees with this page, the documentation wins: fix this page.

Each step says what to run, what you should see, and what to capture. Capture screenshots or text
transcripts **with ids visible and secrets hidden**: never capture an API key, an admin key, a
tunnel client's key file, or a full profile.

## Pick one correlation id first

Choose an id for the whole run, letters, digits and `. _ : -` only, up to 64 characters, e.g.
`e2e-2026-12-05-01`. You will send it from each layer and look for it in the server's log. It is
the thread that ties the screenshots together.

## Step 1 — Local server (validated)

```sh
scripts/background.sh start 8711          # or, in the foreground: .venv/bin/mcp-test-server --port 8711
scripts/background.sh status 8711
scripts/run.sh smoke --port 8711 --correlation-id e2e-2026-12-05-01
grep e2e-2026-12-05-01 ~/.local/state/mcp-test-server/server-8711.log
```

Expect: `RESULT ok`, ten `PASS` lines, and in the server log
`tool=ping call_id=… correlation_id=e2e-2026-12-05-01` twice (one per protocol era).

Capture: **S1** the smoke output; **S2** the server log lines with the correlation id.

## Step 2 — Tunnel client to this server (not yet validated)

What is known (from MCP Tunnel Manager's research of `openai/tunnel-client`, not re-checked here):

- tunnel-client reaches an MCP server over Streamable HTTP with `--mcp.server-url`, or launches a
  stdio server with `--mcp.command`. This server is HTTP: use the URL
  `http://127.0.0.1:8711/mcp`.
- tunnel-client probes an HTTP target at startup with an `initialize` (the 2025 handshake). This
  server answers it; the smoke test's `[legacy]` lines prove that path locally.
- tunnel-client serves its own health page on loopback, by default `127.0.0.1:8080`. If that port
  is already taken by another tunnel on your machine, give it another one with
  `--health.listen-addr 127.0.0.1:0` (or a fixed free port). **Never stop or reuse a tunnel that is
  already running for something else.**
- The long-running client's key is a restricted key with *Tunnels Read + Use* (OpenAI's guide);
  pass it as a reference (`env:NAME` or `file:PATH`), never on the command line.

Through MCP Tunnel Manager: register or create the tunnel with the MCP server URL above, following
that project's own how-to. Directly: follow tunnel-client's README with `--mcp.server-url`.

Expect:

- tunnel-client's health says the MCP component is fine and it is polling (read it the way its
  documentation says; MCP Tunnel Manager shows it as one verdict).
- If this server is **not** running, tunnel-client logs a failed `initialize` (connection refused)
  and its health is not ready. That is the "local MCP down" case, distinct from "tunnel down".

Capture: **S3** tunnel-client (or MCP Tunnel Manager) showing the tunnel ready, with the tunnel id
partly masked if you prefer; **S4** the same with this server stopped (optional, shows the two
health signals are separate).

## Step 3 — ChatGPT sees the tools (not yet validated)

Add the tunnel in ChatGPT as a custom MCP server, as OpenAI's current documentation says
(MCP Tunnel Manager's notes describe a manual flow where you choose the connection type *Tunnel*
and then the tunnel). Keep the tunnel client running while you do it. This server needs no
authentication of its own.

Expect: ChatGPT lists exactly four tools: `ping`, `echo`, `status`, `diagnostics`, all read-only.

Capture: **S5** the tool list in ChatGPT.

## Step 4 — A call goes through (not yet validated)

Ask ChatGPT, for example:

> Call the ping tool of the MCP test server with correlation_id e2e-2026-12-05-01, then call
> diagnostics, and show me the raw results.

Expect:

- `ping` → `"pong": true`, `"correlation_id": "e2e-2026-12-05-01"`, a 32-hex `call_id`, a UTC
  `timestamp`.
- `diagnostics` → a 32-hex `request_id`, `"scope": "application"`, `transport.bind` =
  `127.0.0.1:8711`, and `transport.protocol_version` = whatever the tunnel negotiated (not known
  in advance; record it).
- In the server log: `tool=ping call_id=<same call_id> correlation_id=e2e-2026-12-05-01` and
  `tool=diagnostics request_id=<same request_id>`.

Same id in ChatGPT and in the local log = the call crossed ChatGPT → OpenAI → tunnel client →
this server. Nothing else proves it.

Capture: **S6** ChatGPT's answer with the ids; **S7** the matching server log lines.

Optional: `echo` with a short text and check it comes back unchanged (the text is never logged,
only its length).

## Record the result

When the run is done, record it in this repository (a devlog entry and this page's banner):
date, versions (this server, tunnel-client, ChatGPT surface used), the correlation id, the
negotiated protocol version, pass/fail per step, and the screenshots S1–S7 (secrets hidden). Only
then may the banner above change from NOT YET E2E VALIDATED.

## Stop and clean up

Stop this server with `scripts/background.sh stop 8711` (or Ctrl-C in the foreground). Stop only the tunnel client you started for this test. Removing the
tunnel or its ChatGPT connection is done where you created them.
