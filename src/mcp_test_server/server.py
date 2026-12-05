"""The MCP server: four read-only tools, nothing else.

- ``ping``        proves a request reached this process (fresh id + UTC timestamp).
- ``echo``        gives back the text it was sent.
- ``status``      uptime, version, ready flag of this application.
- ``diagnostics`` a request id and a few non-sensitive facts about this application.

The server reads no file, makes no outbound network call, runs no command, and never
returns environment variables, headers, client addresses, keys or tokens.

``diagnostics`` describes the *application* only. It cannot tell whether a tunnel in front
of it is healthy: a tunnel's health is read from the tunnel client itself.
"""

from __future__ import annotations

import logging
import platform
import re
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from importlib.metadata import version as package_version
from typing import Annotated, Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import ToolAnnotations
from pydantic import Field
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from mcp_test_server import HOST, MCP_PATH, NAME, __version__

log = logging.getLogger("mcp_test_server")

ECHO_LIMIT = 1000
CORRELATION_PATTERN = r"^[A-Za-z0-9._:-]{1,64}$"
READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=False, open_world_hint=False
)

INSTRUCTIONS = (
    "A test target. Tools: ping, echo, status, diagnostics. All are read-only and touch "
    "nothing outside this process. Use ping with a correlation_id to match a call with the "
    "server's local log."
)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _new_id() -> str:
    return uuid.uuid4().hex


class Stats:
    """Process-wide counters. They hold nothing that belongs to one caller."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self.clock = clock
        self.started_monotonic = clock()
        self.started_at = _now()
        self.calls: dict[str, int] = {"ping": 0, "echo": 0, "status": 0, "diagnostics": 0}

    def uptime(self) -> float:
        return round(float(self.clock() - self.started_monotonic), 3)

    def count(self, tool: str) -> None:
        self.calls[tool] = self.calls.get(tool, 0) + 1


def build_server(port: int, stats: Stats | None = None) -> MCPServer:
    """A fresh MCPServer with the four tools and a /healthz liveness route."""
    stats = stats or Stats()
    mcp = MCPServer(NAME, version=__version__, instructions=INSTRUCTIONS)

    @mcp.tool(
        title="Ping",
        description=(
            "Answers pong with a fresh id and a UTC timestamp. Pass an optional "
            "correlation_id (letters, digits, . _ : -, up to 64) to find this call in the "
            "server's local log."
        ),
        annotations=READ_ONLY,
    )
    def ping(
        correlation_id: Annotated[
            str | None, Field(default=None, pattern=CORRELATION_PATTERN)
        ] = None,
    ) -> dict[str, Any]:
        stats.count("ping")
        call_id = _new_id()
        log.info("tool=ping call_id=%s correlation_id=%s", call_id, correlation_id or "-")
        return {
            "pong": True,
            "call_id": call_id,
            "correlation_id": correlation_id,
            "timestamp": _now(),
            "server": NAME,
        }

    @mcp.tool(
        title="Echo",
        description=f"Gives back the text it was sent, unchanged, up to {ECHO_LIMIT} characters.",
        annotations=READ_ONLY,
    )
    def echo(
        text: Annotated[str, Field(min_length=0, max_length=ECHO_LIMIT)],
    ) -> dict[str, Any]:
        stats.count("echo")
        # The text itself is the caller's data: it is returned, never logged.
        log.info("tool=echo length=%d", len(text))
        return {"text": text, "length": len(text)}

    @mcp.tool(
        title="Status",
        description="This application's name, version, uptime in seconds and ready flag.",
        annotations=READ_ONLY,
    )
    def status() -> dict[str, Any]:
        stats.count("status")
        log.info("tool=status")
        return {
            "server": NAME,
            "version": __version__,
            "ready": True,
            "uptime_seconds": stats.uptime(),
            "started_at": stats.started_at,
        }

    @mcp.tool(
        title="Diagnostics",
        description=(
            "A fresh request_id and non-sensitive facts about this application (versions, "
            "endpoint, call counts). Describes the application only, never the tunnel or "
            "network in front of it."
        ),
        annotations=READ_ONLY,
    )
    def diagnostics(ctx: Context) -> dict[str, Any]:
        stats.count("diagnostics")
        request_id = _new_id()
        log.info("tool=diagnostics request_id=%s", request_id)
        return {
            "request_id": request_id,
            "timestamp": _now(),
            "scope": "application",
            "note": (
                "Application diagnostics only. A successful answer proves the request "
                "reached this process; tunnel health is read from the tunnel client."
            ),
            "server": {"name": NAME, "version": __version__},
            "runtime": {
                "python": platform.python_version(),
                "mcp_sdk": package_version("mcp"),
            },
            "transport": {
                "kind": "streamable-http",
                "bind": f"{HOST}:{port}",
                "path": MCP_PATH,
                "stateless": True,
                "protocol_version": ctx.protocol_version,
            },
            "uptime_seconds": stats.uptime(),
            "tool_calls": dict(stats.calls),
        }

    @mcp.custom_route("/healthz", methods=["GET"])  # type: ignore[untyped-decorator]
    async def healthz(_: Request) -> JSONResponse:
        # Liveness of the HTTP listener only. It is not an MCP test.
        return JSONResponse({"status": "ok", "server": NAME, "version": __version__})

    return mcp


class NoStandaloneStream:
    """Answer ``GET /mcp`` with 405.

    A stateless server sends nothing on its own, so it offers no standalone SSE stream; the
    transport allows a 405 here. Without this, a GET opens an empty stream that never ends,
    which looks like a hang and is easily mistaken for an MCP test.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] == "http"
            and scope["method"] == "GET"
            and scope["path"].rstrip("/") == MCP_PATH
        ):
            response = JSONResponse(
                {"error": "GET is not an MCP test. Use: mcp-test-server smoke"},
                status_code=405,
                headers={"Allow": "POST"},
            )
            await response(scope, receive, send)
            return
        await self.app(scope, receive, send)


def build_app(port: int, stats: Stats | None = None) -> ASGIApp:
    """The ASGI app: Streamable HTTP, stateless, JSON answers, localhost Host/Origin checks."""
    mcp = build_server(port, stats)
    app = mcp.streamable_http_app(
        streamable_http_path=MCP_PATH,
        stateless_http=True,
        json_response=True,
        host=HOST,  # makes the SDK enforce localhost-only Host and Origin headers
    )
    return NoStandaloneStream(app)


def tool_names() -> list[str]:
    return ["ping", "echo", "status", "diagnostics"]


def is_safe_correlation_id(value: str) -> bool:
    return re.fullmatch(CORRELATION_PATTERN, value) is not None
