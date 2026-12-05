# Backlog

In order. Nothing here is approved until the owner says so.

1. **E2E run with the owner** (docs/E2E-CHATGPT.md): tunnel-client → this server → ChatGPT, with a
   correlation id, screenshots S1–S7, recorded in a devlog entry; only then lift the
   NOT YET E2E VALIDATED banner.
2. **Windows check on the owner's machine**: `scripts\run.ps1`, then `scripts\run.ps1 smoke`.
3. **MCP Inspector check** on both eras (`--protocol-era modern`), as an extra independent client.
4. MCP Tunnel Manager integration: let its agent reuse this target in its own gates (in that repo,
   by that project's sessions).
5. Optional: a tagged release `v0.1.0` once CI is green and the owner agrees.
