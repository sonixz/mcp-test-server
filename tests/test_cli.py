"""CLI parsing and the rules the source must keep."""

from __future__ import annotations

import argparse
import ast
import pathlib
import socket

import pytest

from mcp_test_server import DEFAULT_PORT, HOST, cli

SRC = pathlib.Path(__file__).resolve().parents[1] / "src" / "mcp_test_server"


def test_host_is_loopback_only():
    assert HOST == "127.0.0.1"


@pytest.mark.parametrize("value", ["0", "65536", "-1", "abc", ""])
def test_parse_port_refuses(value):
    with pytest.raises(argparse.ArgumentTypeError):
        cli.parse_port(value)


def test_default_port(monkeypatch):
    monkeypatch.delenv(cli.PORT_ENV, raising=False)
    assert cli.default_port() == DEFAULT_PORT
    monkeypatch.setenv(cli.PORT_ENV, "9123")
    assert cli.default_port() == 9123
    monkeypatch.setenv(cli.PORT_ENV, "nope")
    with pytest.raises(SystemExit):
        cli.default_port()


def test_no_host_option():
    parser = cli.build_parser()
    with pytest.raises(SystemExit):
        parser.parse_args(["serve", "--host", "0.0.0.0"])  # noqa: S104 - the point of the test


def test_bare_port_means_serve(monkeypatch):
    seen = {}
    monkeypatch.setattr(cli, "serve", lambda port: seen.setdefault("port", port) and 0)
    cli.main(["--port", "9234"])
    assert seen["port"] == 9234


def test_port_in_use_is_reported(capsys):
    with socket.socket() as s:
        s.bind((HOST, 0))
        s.listen()
        port = s.getsockname()[1]
        assert cli.port_is_free(port) is False
        assert cli.serve(port) == 2
    assert "already in use" in capsys.readouterr().err


def test_source_never_binds_beyond_loopback():
    for path in SRC.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "0.0.0.0" not in text, path.name  # noqa: S104
        assert "::" not in text.replace("::1", ""), path.name


def _imported_modules(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_server_makes_no_outbound_calls():
    imported = _imported_modules(SRC / "server.py")
    forbidden = {"httpx", "httpx2", "requests", "urllib", "socket", "subprocess", "aiohttp", "os"}
    assert imported.isdisjoint(forbidden), imported & forbidden
    text = (SRC / "server.py").read_text(encoding="utf-8")
    assert "open(" not in text
    assert "os.environ" not in text and "getenv" not in text
