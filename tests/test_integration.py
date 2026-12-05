"""Integration: the real CLI in a subprocess, reached by a real MCP client over Streamable HTTP."""

from __future__ import annotations

import http.client
import os
import socket
import subprocess
import sys
import time

import pytest
from mcp import Client

from mcp_test_server import HOST
from mcp_test_server.smoke import run_smoke

pytestmark = pytest.mark.integration


def _free_port() -> int:
    with socket.socket() as s:
        s.bind((HOST, 0))
        return s.getsockname()[1]


def _request(port, method, path, headers=None, body=None, host=None):
    conn = http.client.HTTPConnection(HOST, port, timeout=5)
    try:
        conn.putrequest(method, path, skip_host=host is not None)
        if host is not None:
            conn.putheader("Host", host)
        for k, v in (headers or {}).items():
            conn.putheader(k, v)
        data = body.encode() if body else b""
        conn.putheader("Content-Length", str(len(data)))
        conn.endheaders(data)
        resp = conn.getresponse()
        return resp.status, resp.read().decode()
    finally:
        conn.close()


@pytest.fixture(scope="module")
def server():
    port = _free_port()
    env = {**os.environ, "PYTHONUNBUFFERED": "1"}
    proc = subprocess.Popen(  # noqa: S603 - our own CLI
        [sys.executable, "-m", "mcp_test_server", "serve", "--port", str(port)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=env,
        text=True,
    )
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        try:
            if _request(port, "GET", "/healthz")[0] == 200:
                break
        except OSError:
            time.sleep(0.2)
    else:
        proc.kill()
        raise RuntimeError("server did not start:\n" + (proc.stdout.read() if proc.stdout else ""))
    yield port
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def url(port):
    return f"http://{HOST}:{port}/mcp"


@pytest.mark.parametrize("mode", ["legacy", "auto"])
async def test_client_lists_and_calls_tools(server, mode):
    async with Client(url(server), mode=mode) as client:
        names = sorted(t.name for t in (await client.list_tools()).tools)
        assert names == ["diagnostics", "echo", "ping", "status"]
        ping = await client.call_tool("ping", {"correlation_id": "it-1"})
        assert ping.structured_content["correlation_id"] == "it-1"
        echo = await client.call_tool("echo", {"text": "over http"})
        assert echo.structured_content["text"] == "over http"
        status = await client.call_tool("status", {})
        assert status.structured_content["ready"] is True
        diag = await client.call_tool("diagnostics", {})
        proto = diag.structured_content["transport"]["protocol_version"]
        assert proto == ("2026-07-28" if mode == "auto" else proto)
        assert proto


def test_smoke_command_passes(server):
    lines: list[str] = []
    assert run_smoke(url(server), "both", "it-smoke", out=lines.append) == 0
    assert lines[-1] == "RESULT ok"
    assert sum(line.count("PASS") for line in lines) == 10


def test_smoke_reports_unreachable_server():
    lines: list[str] = []
    assert run_smoke(url(_free_port()), "legacy", "x", out=lines.append) == 1
    assert any("FAIL connect" in line for line in lines)


def test_healthz_is_liveness_only(server):
    status, body = _request(server, "GET", "/healthz")
    assert status == 200 and '"ok"' in body


def test_get_on_mcp_is_not_an_mcp_test(server):
    status, body = _request(server, "GET", "/mcp")
    assert status == 405
    assert "smoke" in body


POST_HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}
INIT = (
    '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25",'
    '"capabilities":{},"clientInfo":{"name":"t","version":"0"}}}'
)


def test_raw_initialize_has_no_session(server):
    conn = http.client.HTTPConnection(HOST, server, timeout=5)
    conn.request("POST", "/mcp", body=INIT, headers=POST_HEADERS)
    resp = conn.getresponse()
    resp.read()
    assert resp.status == 200
    assert resp.getheader("mcp-session-id") is None
    conn.close()


def test_foreign_host_is_refused(server):
    status, _ = _request(server, "POST", "/mcp", POST_HEADERS, INIT, host="evil.example")
    assert status == 421


def test_foreign_origin_is_refused(server):
    headers = {**POST_HEADERS, "Origin": "http://evil.example"}
    status, _ = _request(server, "POST", "/mcp", headers, INIT)
    assert status == 403


def test_localhost_origin_is_accepted(server):
    headers = {**POST_HEADERS, "Origin": f"http://localhost:{server}"}
    status, _ = _request(server, "POST", "/mcp", headers, INIT)
    assert status == 200


def _non_loopback_ip() -> str | None:
    # A UDP "connect" sends no packet; it only asks the OS which local address it would use.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # TEST-NET-1, never routed to a real host
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") or ip == "0.0.0.0" else ip  # noqa: S104


def test_listener_is_not_exposed_beyond_loopback(server):
    ip = _non_loopback_ip()
    if ip is None:
        pytest.skip("no non-loopback interface on this machine")
    with socket.socket() as s:
        s.settimeout(2)
        assert s.connect_ex((ip, server)) != 0, f"server reachable on {ip}"
