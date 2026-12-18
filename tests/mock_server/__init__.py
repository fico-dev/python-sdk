"""An in-house HTTP server for the tests: it records requests and answers with queued responses.

It is the stdlib's `http.server` on a free port of `127.0.0.1`, in a thread, as the Rust SDK has its own. Each request
takes the next queued response, or the default one when the queue is empty (404 unless set), after its `delay`. It
never prints.
"""

import json
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, urlsplit

__all__ = ["MockServer", "Request", "Response", "serve"]


@dataclass(frozen=True)
class Request:
    """A request that the server received."""

    method: str
    path: str
    query: dict[str, list[str]]
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:  # noqa: ANN401
        """Return the body, parsed as JSON."""
        return json.loads(self.body)


@dataclass(frozen=True)
class Response:
    """A response that the server sends."""

    status: int = 200
    body: bytes = b""
    headers: dict[str, str] = field(default_factory=dict)
    delay: float = 0.0
    """Seconds to wait before answering, for the tests of time limits."""

    @staticmethod
    def json(value: object, status: int = 200) -> "Response":
        """Return a response with `value` as its JSON body."""
        return Response(status, json.dumps(value).encode(), {"Content-Type": "application/json"})


class MockServer:
    """An HTTP server that records requests and answers with queued responses."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._queue: deque[Response] = deque()
        self._default = Response(404, b'{"error": "no response queued"}', {"Content-Type": "application/json"})
        self._requests: list[Request] = []
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def url(self) -> str:
        """Return the server's base URL, e.g. `http://127.0.0.1:12345`."""
        host, port = self._server.server_address[:2]
        return f"http://{host!s}:{port}"

    @property
    def requests(self) -> list[Request]:
        """Return a copy of the requests received so far, in order."""
        with self._lock:
            return list(self._requests)

    def respond(self, *responses: Response) -> None:
        """Queue `responses`, which the next requests take in order."""
        with self._lock:
            self._queue.extend(responses)

    def default(self, response: Response) -> None:
        """Answer with `response` whenever the queue is empty."""
        with self._lock:
            self._default = response

    def start(self) -> None:
        """Start serving, in a thread."""
        self._thread.start()

    def stop(self) -> None:
        """Stop serving, and close the socket."""
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()

    def _next(self, request: Request) -> Response:
        """Record `request` and return the response it takes."""
        with self._lock:
            self._requests.append(request)
            return self._queue.popleft() if self._queue else self._default

    def _handler(self) -> type[BaseHTTPRequestHandler]:
        """Return the request handler class, bound to this server."""
        server = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def _handle(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                url = urlsplit(self.path)
                request = Request(
                    method=self.command,
                    path=url.path,
                    query=parse_qs(url.query),
                    headers={name.lower(): value for name, value in self.headers.items()},
                    body=body,
                )
                response = server._next(request)
                time.sleep(response.delay)
                try:
                    self.send_response(response.status)
                    for name, value in response.headers.items():
                        self.send_header(name, value)
                    self.send_header("Content-Length", str(len(response.body)))
                    self.end_headers()
                    self.wfile.write(response.body)
                except OSError:
                    # The client stopped waiting, e.g. after its time limit: nobody reads the answer.
                    self.close_connection = True

            do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle  # noqa: N815

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                """Log nothing: the tests check that nothing is printed."""

        return Handler


@contextmanager
def serve() -> Iterator[MockServer]:
    """Run a `MockServer` for the duration of the `with` block."""
    server = MockServer()
    server.start()
    try:
        yield server
    finally:
        server.stop()
