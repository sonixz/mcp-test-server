# CLAUDE.md — MCP Test Server

Way of working: see [LOOP.md](LOOP.md) (loops, missions in `loops/`, devlog in `devlog/`).

A tiny local MCP test server: Streamable HTTP on `127.0.0.1` only, tools `ping`, `echo`, `status`,
`diagnostics`. Public repository: never commit secrets, personal paths, PIDs, private URLs.

## Commands

```sh
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r requirements-dev.txt && .venv/bin/pip install --no-deps -e .
.venv/bin/mcp-test-server [--port N]          # serve http://127.0.0.1:8711/mcp
.venv/bin/mcp-test-server smoke [--port N]    # real MCP smoke test, both protocol eras
.venv/bin/ruff format --check . && .venv/bin/ruff check .
.venv/bin/mypy --strict src
.venv/bin/pytest
```

## Rules

- Never add a `--host` option or bind beyond `127.0.0.1`.
- The server makes no outbound call, reads no file and reflects no environment or header
  (`tests/test_cli.py` checks the imports of `server.py`).
- The ChatGPT path stays marked NOT YET E2E VALIDATED until a real run is recorded.
- Never start, stop or reuse a tunnel that runs for something else.
- Conventional Commits.
