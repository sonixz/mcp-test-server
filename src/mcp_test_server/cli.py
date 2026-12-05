"""Command line: ``mcp-test-server [serve] [--port N]`` and ``mcp-test-server smoke``."""

from __future__ import annotations

import argparse
import errno
import logging
import os
import socket
import sys

from mcp_test_server import DEFAULT_PORT, HOST, MCP_PATH, NAME, __version__

PORT_ENV = "MCP_TEST_SERVER_PORT"


def parse_port(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a port number: {value!r}") from None
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError(f"port must be between 1 and 65535, got {port}")
    return port


def default_port() -> int:
    raw = os.environ.get(PORT_ENV)
    if raw is None or raw == "":
        return DEFAULT_PORT
    try:
        return parse_port(raw)
    except argparse.ArgumentTypeError as exc:
        raise SystemExit(f"{PORT_ENV}: {exc}") from None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=NAME,
        description=(
            f"A tiny local MCP test server (Streamable HTTP on {HOST} only). "
            "With no command, runs 'serve'."
        ),
    )
    parser.add_argument("--version", action="version", version=f"{NAME} {__version__}")
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser("serve", help=f"serve MCP on http://{HOST}:PORT{MCP_PATH}")
    serve.add_argument(
        "--port",
        type=parse_port,
        default=None,
        help=f"local port (default {DEFAULT_PORT}, or ${PORT_ENV})",
    )

    smoke = sub.add_parser(
        "smoke", help="run a real MCP client against a running server and check every tool"
    )
    smoke.add_argument("--url", default=None, help=f"default http://{HOST}:PORT{MCP_PATH}")
    smoke.add_argument("--port", type=parse_port, default=None, help="used when --url is absent")
    smoke.add_argument(
        "--mode",
        choices=["both", "legacy", "modern"],
        default="both",
        help="legacy = initialize handshake (2025 clients); modern = 2026-07-28; default both",
    )
    smoke.add_argument(
        "--correlation-id", default=None, help="id sent with ping (default: generated)"
    )
    return parser


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((HOST, port))
        except OSError as exc:
            if exc.errno in (errno.EADDRINUSE, errno.EACCES, getattr(errno, "WSAEADDRINUSE", -1)):
                return False
            raise
    return True


def serve(port: int) -> int:
    import uvicorn

    from mcp_test_server.server import build_app

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stderr,
    )
    if not port_is_free(port):
        print(
            f"{NAME}: {HOST}:{port} is already in use. Pick another port with --port.",
            file=sys.stderr,
        )
        return 2
    logging.getLogger("mcp").setLevel(logging.WARNING)
    app = build_app(port)
    print(f"{NAME} {__version__} serving MCP on http://{HOST}:{port}{MCP_PATH}", file=sys.stderr)
    print(f"liveness (not an MCP test): http://{HOST}:{port}/healthz", file=sys.stderr)
    print(f"MCP smoke test: {NAME} smoke --port {port}", file=sys.stderr)
    # The bind address is fixed. Nothing here listens beyond the loopback interface.
    uvicorn.run(app, host=HOST, port=port, log_level="warning", access_log=False)
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # 'mcp-test-server --port 9000' means 'mcp-test-server serve --port 9000'.
    if argv and argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
        argv.insert(0, "serve")
    args = build_parser().parse_args(argv)
    command = args.command or "serve"
    port = getattr(args, "port", None) or default_port()
    if command == "serve":
        return serve(port)
    if command == "smoke":
        from mcp_test_server.smoke import run_smoke

        url = args.url or f"http://{HOST}:{port}{MCP_PATH}"
        return run_smoke(url, args.mode, args.correlation_id)
    raise AssertionError(command)


if __name__ == "__main__":
    raise SystemExit(main())
