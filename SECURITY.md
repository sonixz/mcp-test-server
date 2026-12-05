# Security

## What this server promises

- **Loopback only.** It binds `127.0.0.1`; there is no option to listen elsewhere. Requests with a
  `Host` other than `127.0.0.1`, `localhost` or `[::1]` get 421; with a foreign `Origin`, 403
  (DNS-rebinding protection from the MCP SDK).
- **No secrets.** It needs no key, reads no environment variable except its optional port, and
  never returns or logs environment variables, headers, client addresses, keys or tokens.
- **No side effects.** Four read-only tools; no file access, no command execution, no outbound
  network call from the server process.
- **Small logs.** One line per tool call with ids only; the `echo` text is never logged.
- **Bounded input.** `echo` takes at most 1,000 characters, `correlation_id` at most 64 safe
  characters; the SDK caps request bodies at 4 MiB.

## What it does not protect

It has no authentication: any process on the same machine can call it. Do not run it on a shared
machine where that matters. When it sits behind a tunnel, the tunnel decides who can reach it; read
the tunnel provider's documentation.

## Reporting

Please report a vulnerability privately through GitHub's *Report a vulnerability* (Security tab of
this repository), not in a public issue.
