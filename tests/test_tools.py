"""Unit tests: the four tools, their schemas and what they never reveal (in-process client)."""

from __future__ import annotations

import json
import os
import re

import pytest
from mcp import Client

from mcp_test_server import NAME, __version__
from mcp_test_server.server import ECHO_LIMIT, Stats, build_server, is_safe_correlation_id

PORT = 8711


@pytest.fixture
def server():
    return build_server(PORT)


async def call(server, name, args=None):
    async with Client(server) as client:
        return await client.call_tool(name, args or {})


def data(result):
    assert not result.is_error, result.content
    return result.structured_content


async def test_exactly_four_tools(server):
    async with Client(server) as client:
        tools = (await client.list_tools()).tools
    assert sorted(t.name for t in tools) == ["diagnostics", "echo", "ping", "status"]


async def test_every_tool_is_read_only_and_closed_world(server):
    async with Client(server) as client:
        tools = (await client.list_tools()).tools
    for tool in tools:
        a = tool.annotations
        assert a is not None, tool.name
        assert a.read_only_hint is True, tool.name
        assert a.destructive_hint is False, tool.name
        assert a.open_world_hint is False, tool.name
        assert tool.description, tool.name
        assert tool.output_schema is not None, tool.name


async def test_input_schemas(server):
    async with Client(server) as client:
        tools = {t.name: t.input_schema for t in (await client.list_tools()).tools}
    echo = tools["echo"]
    assert echo["required"] == ["text"]
    assert echo["properties"]["text"]["type"] == "string"
    assert echo["properties"]["text"]["maxLength"] == ECHO_LIMIT
    ping = tools["ping"]
    assert "required" not in ping or ping["required"] == []
    assert "correlation_id" in ping["properties"]
    assert tools["status"]["properties"] == {}
    assert tools["diagnostics"]["properties"] == {}  # Context is not a caller argument


async def test_ping(server):
    d = data(await call(server, "ping"))
    assert d["pong"] is True
    assert re.fullmatch(r"[0-9a-f]{32}", d["call_id"])
    assert d["timestamp"].endswith("Z")
    assert d["correlation_id"] is None
    assert d["server"] == NAME


async def test_ping_echoes_correlation_id(server):
    d = data(await call(server, "ping", {"correlation_id": "e2e-2026-12-05.A1"}))
    assert d["correlation_id"] == "e2e-2026-12-05.A1"


@pytest.mark.parametrize("bad", ["", "has space", "x" * 65, "<script>", "a/b"])
async def test_ping_refuses_unsafe_correlation_id(server, bad):
    result = await call(server, "ping", {"correlation_id": bad})
    assert result.is_error
    assert not is_safe_correlation_id(bad)


async def test_ping_ids_are_fresh(server):
    a = data(await call(server, "ping"))["call_id"]
    b = data(await call(server, "ping"))["call_id"]
    assert a != b


@pytest.mark.parametrize("text", ["hello", "", "émoji ✓ 🚀", "x" * ECHO_LIMIT])
async def test_echo_returns_text_unchanged(server, text):
    d = data(await call(server, "echo", {"text": text}))
    assert d == {"text": text, "length": len(text)}


async def test_echo_refuses_too_long(server):
    result = await call(server, "echo", {"text": "x" * (ECHO_LIMIT + 1)})
    assert result.is_error


async def test_echo_requires_text(server):
    result = await call(server, "echo", {})
    assert result.is_error


async def test_status():
    ticks = iter([100.0, 142.5])
    server = build_server(PORT, Stats(clock=lambda: next(ticks)))
    d = data(await call(server, "status"))
    assert d["ready"] is True
    assert d["version"] == __version__
    assert d["server"] == NAME
    assert d["uptime_seconds"] == 42.5


async def test_diagnostics_shape(server):
    d = data(await call(server, "diagnostics"))
    assert re.fullmatch(r"[0-9a-f]{32}", d["request_id"])
    assert d["scope"] == "application"
    assert "tunnel" in d["note"]
    assert set(d) == {
        "request_id",
        "timestamp",
        "scope",
        "note",
        "server",
        "runtime",
        "transport",
        "uptime_seconds",
        "tool_calls",
    }
    assert d["transport"]["bind"] == f"127.0.0.1:{PORT}"
    assert d["transport"]["stateless"] is True
    assert d["tool_calls"]["diagnostics"] == 1


async def test_diagnostics_reveals_no_environment(server, monkeypatch):
    monkeypatch.setenv("FAKE_API_KEY_FOR_TEST", "sk-test-not-a-real-key-123456")
    d = data(await call(server, "diagnostics"))
    text = json.dumps(d)
    assert "sk-test-not-a-real-key" not in text
    for key, value in os.environ.items():
        if len(value) >= 8 and not value.isdigit():
            assert value not in text, f"value of ${key} leaked"
    for word in ("header", "env", "token", "authorization", "cookie", "client_ip", "remote"):
        assert word not in {k.lower() for k in _all_keys(d)}


def _all_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _all_keys(v)


async def test_counters_follow_calls(server):
    await call(server, "ping")
    await call(server, "echo", {"text": "a"})
    d = data(await call(server, "diagnostics"))
    assert d["tool_calls"] == {"ping": 1, "echo": 1, "status": 0, "diagnostics": 1}
