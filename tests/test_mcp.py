"""Tests of `fico_sdk.mcp`: the MCP server over stdio and HTTP, served from a profile in a temporary FICO home.

A server blocks its process until its transport closes, and the stdio one owns the process's stdin and stdout, so each
test serves from a child process, as an MCP client starts one. The errors that happen before anything is served are
tested in this process.
"""

import json
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import IO, Any

import pytest

import fico_sdk
from fico_sdk import InvalidError, NotFoundError, ServeError, mcp
from fico_sdk.mcp import Mode
from mock_server import MockServer

API_KEY = "mcp-key-41d7"
"""The API key of the profile that `write_profile` writes."""

PROTOCOL_VERSION = "2025-06-18"
"""The MCP protocol version that the test clients speak."""

TIMEOUT = 30.0
"""How long a test waits for a server, in seconds, so that a server that stops answering fails its test."""


@pytest.fixture(autouse=True)
def no_fico_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unset the variables that would replace the test's profile, so that only `config.yaml` configures the server."""
    for name in ("FICO_PROFILE", "FICO_ENDPOINT", "FICO_API_KEY"):
        monkeypatch.delenv(name, raising=False)


def write_profile(home: Path, endpoint: str) -> None:
    """Write `config.yaml` into `home`, with a default API key profile on `endpoint`."""
    (home / "config.yaml").write_text(
        "default_profile: test\n"
        "profiles:\n"
        "  test:\n"
        "    auth_type: api_key\n"
        f"    endpoint: {endpoint}\n"
        f"    api_key: {API_KEY}\n"
    )


def start(function: str, **kwargs: object) -> subprocess.Popen[bytes]:
    """Start a child process that calls `fico_sdk.mcp.<function>(**kwargs)`, with its stdio on pipes."""
    code = f"import json, sys\nfrom fico_sdk import mcp\nmcp.{function}(**json.loads(sys.argv[1]))\n"
    return subprocess.Popen(
        [sys.executable, "-c", code, json.dumps(kwargs)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=dict(os.environ),
    )


class StdioClient:
    """An MCP client of a server that `serve_stdio` runs in a child process."""

    def __init__(self, **kwargs: object) -> None:
        self.process = start("serve_stdio", **kwargs)
        self.lines: queue.Queue[bytes] = queue.Queue()
        self.next_id = 1
        assert self.process.stdout is not None
        threading.Thread(target=self._read, args=(self.process.stdout,), daemon=True).start()

    def _read(self, stdout: IO[bytes]) -> None:
        """Queue each line of the server's stdout, then `b""` when it closes."""
        for line in stdout:
            self.lines.put(line)
        self.lines.put(b"")

    def _send(self, message: dict[str, Any]) -> None:
        """Write `message` as a line of the server's stdin."""
        assert self.process.stdin is not None
        self.process.stdin.write(json.dumps(message).encode() + b"\n")
        self.process.stdin.flush()

    def request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Send a request, and return its response: the next message with its ID."""
        request_id = self.next_id
        self.next_id += 1
        self._send({"jsonrpc": "2.0", "id": request_id, "method": method, "params": params})
        while True:
            line = self.lines.get(timeout=TIMEOUT)
            assert line, f"the server closed stdout: {self.stderr()!r}"
            message: dict[str, Any] = json.loads(line)
            if message.get("id") == request_id:
                return message

    def initialize(self) -> dict[str, Any]:
        """Start the session, and return the result of `initialize`."""
        params = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "fico-sdk-tests", "version": "0"},
        }
        result: dict[str, Any] = self.request("initialize", params)["result"]
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def tools(self) -> list[dict[str, Any]]:
        """Return the tools that the server advertises."""
        tools: list[dict[str, Any]] = self.request("tools/list", {})["result"]["tools"]
        return tools

    def call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Call the tool `name`, and return its result."""
        result: dict[str, Any] = self.request("tools/call", {"name": name, "arguments": arguments})["result"]
        return result

    def close(self) -> int:
        """Close the server's stdin, and return its exit code once it exits."""
        assert self.process.stdin is not None
        self.process.stdin.close()
        return self.process.wait(timeout=TIMEOUT)

    def stderr(self) -> bytes:
        """Return what the server wrote on stderr, once it exited."""
        assert self.process.stderr is not None
        if self.process.poll() is None:
            self.process.kill()
            self.process.wait(timeout=TIMEOUT)
        return self.process.stderr.read()


@pytest.fixture
def stdio() -> Iterator[list[StdioClient]]:
    """The stdio clients that a test starts, with `connect`; each server is killed if the test leaves it running."""
    clients: list[StdioClient] = []
    yield clients
    for client in clients:
        if client.process.poll() is None:
            client.process.kill()
            client.process.wait(timeout=TIMEOUT)
        for pipe in (client.process.stdin, client.process.stdout, client.process.stderr):
            if pipe is not None:
                pipe.close()


def connect(clients: list[StdioClient], **kwargs: object) -> StdioClient:
    """Start a stdio server with `kwargs`, initialize its session, and return its client."""
    client = StdioClient(**kwargs)
    clients.append(client)
    client.initialize()
    return client


def names(tools: list[dict[str, Any]]) -> set[str]:
    """Return the names of `tools`."""
    return {tool["name"] for tool in tools}


def test_mode_has_the_rust_modes() -> None:
    assert [mode.value for mode in Mode] == ["default", "minimal", "granular"]


def test_serve_stdio_answers_initialize_and_lists_the_tools(
    home: Path, server: MockServer, stdio: list[StdioClient]
) -> None:
    write_profile(home, server.url)
    client = StdioClient()
    stdio.append(client)
    info = client.initialize()
    assert info["serverInfo"]["name"] == "fico"
    assert info["serverInfo"]["version"] == fico_sdk.RUST_SDK_VERSION
    tools = client.tools()
    assert len(tools) == 20
    assert {"decision_run_create", "decision_local_run_create", "fico_operation_search"} <= names(tools)
    assert client.close() == 0
    # stdout carried only the protocol, and the SDK wrote nothing else.
    assert client.stderr() == b""


def test_serve_stdio_acts_with_the_profile(home: Path, server: MockServer, stdio: list[StdioClient]) -> None:
    write_profile(home, server.url)
    client = connect(stdio, mode="granular")
    result = client.call("decision_platform_workspace_exists", {"workspace_id": "routing"})
    # The mock server answers 404 by default.
    assert result["structuredContent"] == {"result": False}
    [request] = server.requests
    assert request.path == "/v1/applications/routing"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    assert request.headers["user-agent"] == (f"fico-sdk-python/{fico_sdk.VERSION} fico-sdk/{fico_sdk.RUST_SDK_VERSION}")


@pytest.mark.parametrize(
    ("kwargs", "count"),
    [
        ({"mode": "default"}, 20),
        ({"mode": "minimal"}, 4),
        ({"mode": "granular"}, 101),
        ({"mode": "granular", "admin": True}, 119),
    ],
)
def test_serve_stdio_advertises_the_tools_of_its_mode(
    home: Path, server: MockServer, stdio: list[StdioClient], kwargs: dict[str, object], count: int
) -> None:
    write_profile(home, server.url)
    tools = connect(stdio, **kwargs).tools()
    assert len(tools) == count
    assert ("decision_platform_account_get" in names(tools)) is bool(kwargs.get("admin"))


def test_serve_stdio_read_only_advertises_only_the_tools_that_read(
    home: Path, server: MockServer, stdio: list[StdioClient]
) -> None:
    write_profile(home, server.url)
    every = connect(stdio, mode="granular").tools()
    reads = connect(stdio, mode="granular", read_only=True).tools()
    assert names(reads) == {tool["name"] for tool in every if tool["annotations"]["readOnlyHint"]}
    assert len(reads) < len(every)


def test_serve_stdio_without_a_profile_serves_only_the_local_tools(home: Path, stdio: list[StdioClient]) -> None:
    client = connect(stdio, mode="granular")
    assert client.call("decision_local_workspace_list", {})["structuredContent"] == {"result": []}
    result = client.call("decision_platform_workspace_exists", {"workspace_id": "routing"})
    assert result["isError"] is True
    assert "needs the platform" in result["content"][0]["text"]
    assert client.close() == 0


def test_serve_stdio_fails_for_a_profile_that_does_not_exist(home: Path, server: MockServer) -> None:
    write_profile(home, server.url)
    with pytest.raises(NotFoundError) as caught:
        mcp.serve_stdio(profile="missing", home=home)
    assert caught.value.id == "missing"


def test_serve_stdio_rejects_an_unknown_mode(home: Path) -> None:
    with pytest.raises(ValueError, match="everything"):
        mcp.serve_stdio(home=home, mode="everything")  # type: ignore[arg-type]


def free_port() -> int:
    """Return a TCP port of `127.0.0.1` that nothing listens on now."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def post(port: int, message: dict[str, Any], host: str | None = None) -> tuple[int, dict[str, Any] | None]:
    """Post a JSON-RPC message as MCP clients do, and return the status and the JSON body."""
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/",
        data=json.dumps(message).encode(),
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
            "MCP-Protocol-Version": PROTOCOL_VERSION,
        },
        method="POST",
    )
    if host is not None:
        request.add_header("Host", host)
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            status: int = response.status
            body = response.read()
    except urllib.error.HTTPError as error:
        return error.code, None
    return status, json.loads(body) if body else None


def initialize_http(process: subprocess.Popen[bytes], port: int) -> dict[str, Any]:
    """Wait until the server in `process` answers on `port`, and return the result of `initialize`."""
    message = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "fico-sdk-tests", "version": "0"},
        },
    }
    deadline = time.monotonic() + TIMEOUT
    while True:
        assert process.poll() is None, process.communicate()[1]
        try:
            status, body = post(port, message)
        except (ConnectionError, urllib.error.URLError):
            assert time.monotonic() < deadline, "the server never answered"
            time.sleep(0.1)
            continue
        assert status == 200
        assert body is not None
        result: dict[str, Any] = body["result"]
        return result


def stop(process: subprocess.Popen[bytes]) -> None:
    """Stop the server in `process`: with a Ctrl-C where there are signals, which it must obey, else by killing it."""
    if process.poll() is None:
        if sys.platform == "win32":
            process.kill()
        else:
            process.send_signal(signal.SIGINT)
        process.communicate(timeout=TIMEOUT)


def test_serve_http_answers_on_a_free_port(home: Path, server: MockServer) -> None:
    write_profile(home, server.url)
    port = free_port()
    process = start("serve_http", port=port)
    try:
        info = initialize_http(process, port)
        assert info["serverInfo"]["name"] == "fico"
        status, body = post(port, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        assert status == 200
        assert body is not None
        tools = body["result"]["tools"]
        # Remote mode leaves out the local tools.
        assert len(tools) == 15
        assert "decision_local_run_create" not in names(tools)
        # The default allowed hosts protect a server on this machine from DNS rebinding.
        status, _ = post(port, {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}}, "rebind.example.com")
        assert status == 403
    finally:
        stop(process)
    assert process.returncode is not None


def test_serve_http_takes_its_allowed_hosts(home: Path, server: MockServer) -> None:
    write_profile(home, server.url)
    port = free_port()
    process = start("serve_http", port=port, allowed_hosts=[f"127.0.0.1:{port}", "mcp.example.com"])
    try:
        initialize_http(process, port)
        status, _ = post(port, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, "mcp.example.com")
        assert status == 200
        status, _ = post(port, {"jsonrpc": "2.0", "id": 3, "method": "tools/list", "params": {}}, "localhost")
        assert status == 403
    finally:
        stop(process)


def test_serve_http_needs_a_profile(home: Path) -> None:
    with pytest.raises(InvalidError, match="no profile is configured"):
        mcp.serve_http(port=free_port(), home=home)


def test_serve_http_fails_on_a_port_in_use(home: Path, server: MockServer) -> None:
    write_profile(home, server.url)
    with socket.socket() as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen()
        port = busy.getsockname()[1]
        with pytest.raises(ServeError) as caught:
            mcp.serve_http(port=port, home=home)
    assert caught.value.reason == f"could not listen on 127.0.0.1:{port}"


def test_serve_http_rejects_a_host_that_is_not_an_ip_address(home: Path) -> None:
    with pytest.raises(ValueError, match="invalid `host`"):
        mcp.serve_http(host="localhost", home=home)


def test_serve_http_rejects_a_string_as_allowed_hosts(home: Path) -> None:
    with pytest.raises(TypeError):
        mcp.serve_http(allowed_hosts="localhost", home=home)
