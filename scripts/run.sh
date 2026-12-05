#!/usr/bin/env sh
# Start MCP Test Server on 127.0.0.1. Creates .venv on first run. Arguments are passed on:
#   scripts/run.sh                 serve on the default port (8711)
#   scripts/run.sh --port 9000     serve on another port
#   scripts/run.sh smoke           run the MCP smoke test against a running server
set -eu
cd "$(dirname "$0")/.."
if [ ! -x .venv/bin/mcp-test-server ]; then
  python3 -m venv .venv
  .venv/bin/pip install --quiet --require-hashes -r requirements.txt
  .venv/bin/pip install --quiet --no-deps -e .
fi
exec .venv/bin/mcp-test-server "$@"
