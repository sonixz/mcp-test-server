"""An MCP smoke test: a real MCP client calls every tool and checks the answers.

This is the test to run, not ``curl`` on ``/mcp``: a plain HTTP GET there says nothing
about MCP (this server answers it with 405).
"""

from __future__ import annotations

import re
import sys
import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import anyio
from mcp import Client

EXPECTED_TOOLS = {"ping", "echo", "status", "diagnostics"}
ECHO_TEXT = "hello from mcp-test-server smoke"
HEX32 = re.compile(r"^[0-9a-f]{32}$")


class Check:
    def __init__(self, out: Callable[[str], None]) -> None:
        self.out = out
        self.failures = 0

    def ok(self, label: str, detail: str = "") -> None:
        self.out(f"PASS {label}" + (f"  {detail}" if detail else ""))

    def fail(self, label: str, detail: str) -> None:
        self.failures += 1
        self.out(f"FAIL {label}  {detail}")


def _structured(result: Any) -> dict[str, Any]:
    data = getattr(result, "structured_content", None)
    if data is None:
        data = getattr(result, "structuredContent", None)
    return data if isinstance(data, dict) else {}


async def smoke_once(url: str, mode: str, correlation_id: str, out: Callable[[str], None]) -> int:
    """Run every check in one connection mode; return the number of failures."""
    check = Check(lambda line: out(f"[{mode}] {line}"))
    async with Client(url, mode=mode if mode == "legacy" else "auto") as client:
        tools = await client.list_tools()
        names = {t.name for t in tools.tools}
        if names == EXPECTED_TOOLS:
            check.ok("tools/list", ", ".join(sorted(names)))
        else:
            check.fail("tools/list", f"expected {sorted(EXPECTED_TOOLS)}, got {sorted(names)}")

        async def call(name: str, args: dict[str, Any]) -> dict[str, Any]:
            result = await client.call_tool(name, args)
            if getattr(result, "is_error", False) or getattr(result, "isError", False):
                check.fail(name, f"tool returned an error: {result.content!r:.200}")
                return {}
            return _structured(result)

        async def ping() -> None:
            data = await call("ping", {"correlation_id": correlation_id})
            if data.get("pong") is True and data.get("correlation_id") == correlation_id:
                check.ok("ping", f"correlation_id={correlation_id} call_id={data.get('call_id')}")
            elif data:
                check.fail("ping", f"unexpected answer {data!r:.200}")

        async def echo() -> None:
            data = await call("echo", {"text": ECHO_TEXT})
            if data.get("text") == ECHO_TEXT:
                check.ok("echo", repr(ECHO_TEXT))
            elif data:
                check.fail("echo", f"unexpected answer {data!r:.200}")

        async def status() -> None:
            data = await call("status", {})
            if data.get("ready") is True and isinstance(data.get("uptime_seconds"), int | float):
                check.ok(
                    "status", f"version={data.get('version')} uptime={data['uptime_seconds']}s"
                )
            elif data:
                check.fail("status", f"unexpected answer {data!r:.200}")

        async def diagnostics() -> None:
            data = await call("diagnostics", {})
            rid = str(data.get("request_id", ""))
            if HEX32.match(rid) and data.get("scope") == "application":
                proto = (data.get("transport") or {}).get("protocol_version")
                check.ok("diagnostics", f"request_id={rid} protocol={proto}")
            elif data:
                check.fail("diagnostics", f"unexpected answer {data!r:.200}")

        steps: list[Callable[[], Awaitable[None]]] = [ping, echo, status, diagnostics]
        for step in steps:
            await step()
    return check.failures


def _root_cause(exc: BaseException) -> BaseException:
    while isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        exc = exc.exceptions[0]
    return exc


def run_smoke(
    url: str,
    mode: str = "both",
    correlation_id: str | None = None,
    out: Callable[[str], None] = print,
) -> int:
    correlation_id = correlation_id or f"smoke-{uuid.uuid4().hex[:12]}"
    modes = ["legacy", "modern"] if mode == "both" else [mode]
    out(f"MCP smoke test against {url} (correlation_id={correlation_id})")
    failures = 0
    for m in modes:
        try:
            failures += anyio.run(smoke_once, url, m, correlation_id, out)
        except Exception as exc:  # connection refused, protocol error, ...
            failures += 1
            root = _root_cause(exc)
            out(f"[{m}] FAIL connect  {type(root).__name__}: {str(root)[:200]}")
    out("RESULT ok" if failures == 0 else f"RESULT failed ({failures} failure(s))")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(run_smoke(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8711/mcp"))
