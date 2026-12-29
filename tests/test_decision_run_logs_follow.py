"""Tests of following a run's logs: `Platform.follow_run_logs` against the mock server, and `Local.follow_run_logs`
against run directories that `support.local_run` writes."""

import json
import signal
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from fico_sdk.decision import PollingOptions, TimestampedRunLog
from fico_sdk.errors import InvalidError, NotFoundError, StatusError, WaitError
from mock_server import MockServer, Response
from support import TOKEN, local, platform, write_workspace
from support.local_run import RUN_ID, append_log, set_status

SAMPLES = Path(__file__).parent / "drift" / "samples"

WORKSPACE: dict[str, Any] = json.loads((SAMPLES / "workspace.json").read_text(encoding="utf-8"))["Workspace"][0]
"""A workspace, as the Rust SDK emits it."""

PATH = "/v1/applications/routing/runs/run-123/logs/live"


class Stop(Exception):
    """What the tests' callbacks raise."""


def fast(max_tries: int | None = None) -> PollingOptions:
    """Return polling options that wait 10 ms between checks, with at most `max_tries` checks."""
    return PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=max_tries)


def page(items: list[tuple[str, str]], status: str, token: str | None = None) -> Response:
    """Return a `logs/live` response with `items`, as `(timestamp, log)` pairs."""
    body: dict[str, Any] = {"items": [{"timestamp": stamp, "log": log} for stamp, log in items], "status_v2": status}
    if token is not None:
        body["next_page_token"] = token
    return Response.json(body)


def entry(timestamp: str, log: str) -> TimestampedRunLog:
    """Return the entry that the Rust SDK hands over for `timestamp` and `log`."""
    return TimestampedRunLog.from_dict({"timestamp": timestamp, "log": log})


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def assert_stopped(server: MockServer) -> None:
    """Assert that no request reaches `server` anymore: the follow was dropped."""
    time.sleep(0.2)
    seen = len(server.requests)
    time.sleep(0.3)
    assert len(server.requests) == seen


@pytest.fixture
def src(tmp_path: Path) -> Path:
    """A workspace, `routing`, in a temporary directory."""
    return write_workspace(tmp_path / "routing")


# Platform


def test_follow_run_logs_hands_over_each_entry_in_order_and_returns_them_sorted(server: MockServer) -> None:
    server.respond(
        page([("2026-10-07T14:19:02Z", "start")], "running", "2026-10-07T14:19:02Z"),
        page(
            [("2026-10-07T14:19:04Z", "solving"), ("2026-10-07T14:19:03.5Z", "late")], "running", "2026-10-07T14:19:04Z"
        ),
        page([("2026-10-07T14:19:05Z", "done")], "succeeded"),
    )
    seen: list[tuple[TimestampedRunLog, int]] = []
    entries = platform(server).follow_run_logs(
        workspace_id="routing",
        run_id="run-123",
        polling=fast(),
        on_entry=lambda entry: seen.append((entry, threading.get_ident())),
    )

    assert [entry.log for entry, _ in seen] == ["start", "solving", "late", "done"]
    assert {thread for _, thread in seen} == {threading.get_ident()}
    assert entries == [
        entry("2026-10-07T14:19:02Z", "start"),
        entry("2026-10-07T14:19:03.5Z", "late"),
        entry("2026-10-07T14:19:04Z", "solving"),
        entry("2026-10-07T14:19:05Z", "done"),
    ]
    assert entries[1].timestamp == datetime(2026, 10, 7, 14, 19, 3, 500000, tzinfo=UTC)
    assert sorted(entry.log for entry, _ in seen) == sorted(entry.log for entry in entries)

    assert calls(server) == [f"GET {PATH}"] * 3
    assert [request.query for request in server.requests] == [
        {},
        {"since": ["2026-10-07T14:19:02Z"]},
        {"since": ["2026-10-07T14:19:04Z"]},
    ]
    assert server.requests[0].headers["authorization"] == f"Bearer {TOKEN}"


def test_follow_run_logs_with_the_defaults_returns_every_entry(server: MockServer) -> None:
    server.respond(page([("2026-10-07T14:19:02Z", "start"), ("2026-10-07T14:19:03Z", "done")], "succeeded"))
    entries = platform(server).follow_run_logs(workspace_id="routing", run_id="run-123")

    assert entries == [entry("2026-10-07T14:19:02Z", "start"), entry("2026-10-07T14:19:03Z", "done")]
    assert calls(server) == [f"GET {PATH}"]


def test_follow_run_logs_gives_up_after_max_tries(server: MockServer) -> None:
    server.respond(
        page([("2026-10-07T14:19:02Z", "one")], "running"),
        page([("2026-10-07T14:19:03Z", "two")], "running"),
    )
    seen: list[str] = []
    with pytest.raises(WaitError, match="`max_tries`"):
        platform(server).follow_run_logs(
            workspace_id="routing",
            run_id="run-123",
            polling=fast(max_tries=2),
            on_entry=lambda entry: seen.append(entry.log),
        )
    assert seen == ["one", "two"]
    assert calls(server) == [f"GET {PATH}"] * 2


def test_follow_run_logs_refuses_an_invalid_duration_before_any_request(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="delay"):
        platform(server).follow_run_logs(workspace_id="routing", run_id="run-123", polling=PollingOptions(delay=-1))
    assert server.requests == []


def test_follow_run_logs_stops_with_the_exception_of_its_callback(server: MockServer) -> None:
    server.respond(page([("2026-10-07T14:19:02Z", "one"), ("2026-10-07T14:19:03Z", "two")], "running"))
    server.default(page([], "running"))
    error = Stop("stop following")
    seen: list[str] = []

    def on_entry(entry: TimestampedRunLog) -> None:
        seen.append(entry.log)
        raise error

    with pytest.raises(Stop) as raised:
        platform(server).follow_run_logs(workspace_id="routing", run_id="run-123", polling=fast(), on_entry=on_entry)
    assert raised.value is error
    assert seen == ["one"]
    assert_stopped(server)


def test_follow_run_logs_callback_may_call_the_sdk(server: MockServer) -> None:
    server.respond(
        page([("2026-10-07T14:19:02Z", "one"), ("2026-10-07T14:19:03Z", "two")], "succeeded"),
        Response.json(WORKSPACE),
        Response.json(WORKSPACE),
    )
    root = platform(server)
    names: list[str | None] = []
    entries = root.follow_run_logs(
        workspace_id="routing",
        run_id="run-123",
        polling=fast(),
        on_entry=lambda _: names.append(root.get_workspace(workspace_id="routing").name),
    )

    assert len(entries) == 2
    assert names == [WORKSPACE["name"]] * 2
    assert calls(server) == [f"GET {PATH}", "GET /v1/applications/routing", "GET /v1/applications/routing"]


def test_follow_run_logs_reports_a_missing_run(server: MockServer) -> None:
    server.respond(Response.json({"error": "not found"}, status=404))
    seen: list[TimestampedRunLog] = []
    with pytest.raises(StatusError) as raised:
        platform(server).follow_run_logs(workspace_id="routing", run_id="run-123", polling=fast(), on_entry=seen.append)
    assert raised.value.status == 404
    assert seen == []


def test_ctrl_c_cancels_a_follow(server: MockServer) -> None:
    server.default(page([], "running"))
    timer = threading.Timer(0.3, signal.raise_signal, (signal.SIGINT,))
    timer.start()
    started = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        platform(server).follow_run_logs(workspace_id="routing", run_id="run-123", polling=fast())
    timer.join()
    assert time.monotonic() - started < 5
    assert_stopped(server)


# Local


def test_local_follow_run_logs_reads_a_growing_log_file_to_the_runs_end(home: Path, src: Path) -> None:
    set_status(src, "running")
    append_log(src, "start\n")
    started = threading.Event()
    seen: list[tuple[str, int]] = []

    def write() -> None:
        # Only once the follow handed over the first line, so that it reads the file as it grows.
        assert started.wait(10)
        for i in range(20):
            append_log(src, f"line {i}\n")
            time.sleep(0.003)
        append_log(src, "last\n")
        set_status(src, "succeeded")

    def on_line(line: str) -> None:
        seen.append((line, threading.get_ident()))
        started.set()

    writer = threading.Thread(target=write)
    writer.start()
    try:
        lines = local(home).follow_run_logs(run_id=RUN_ID, src=src, polling=fast(), on_line=on_line)
    finally:
        started.set()
        writer.join()

    expected = ["start", *(f"line {i}" for i in range(20)), "last"]
    assert [line for line, _ in seen] == expected
    assert {thread for _, thread in seen} == {threading.get_ident()}
    assert lines == expected


def test_local_follow_run_logs_with_the_defaults_returns_every_line(home: Path, src: Path) -> None:
    set_status(src, "succeeded")
    append_log(src, "one\r\ntwo\n\nend \U0001f600")
    assert local(home).follow_run_logs(run_id=RUN_ID, src=src) == ["one", "two", "", "end \U0001f600"]


def test_local_follow_run_logs_holds_back_a_partial_line_until_the_run_is_final(home: Path, src: Path) -> None:
    set_status(src, "running")
    append_log(src, "one\ntw")
    seen: list[str] = []
    with pytest.raises(WaitError, match="`max_tries`"):
        local(home).follow_run_logs(run_id=RUN_ID, src=src, polling=fast(max_tries=2), on_line=seen.append)
    assert seen == ["one"]

    set_status(src, "failed")
    assert local(home).follow_run_logs(run_id=RUN_ID, src=src, polling=fast(max_tries=1)) == ["one", "tw"]


def test_local_follow_run_logs_stops_with_the_exception_of_its_callback(home: Path, src: Path) -> None:
    set_status(src, "running")
    append_log(src, "one\ntwo\n")
    error = Stop("stop following")
    seen: list[str] = []

    def on_line(line: str) -> None:
        seen.append(line)
        raise error

    with pytest.raises(Stop) as raised:
        local(home).follow_run_logs(run_id=RUN_ID, src=src, polling=fast(), on_line=on_line)
    assert raised.value is error
    assert seen == ["one"]


def test_local_follow_run_logs_reports_an_unknown_run(home: Path, src: Path) -> None:
    seen: list[str] = []
    with pytest.raises(NotFoundError) as raised:
        local(home).follow_run_logs(run_id=RUN_ID, src=src, polling=fast(), on_line=seen.append)
    assert (raised.value.kind, raised.value.id) == ("local run", RUN_ID)
    assert seen == []


def test_local_follow_run_logs_refuses_a_run_id_outside_the_runs_directory(home: Path, src: Path) -> None:
    with pytest.raises(InvalidError, match="not a valid local run ID"):
        local(home).follow_run_logs(run_id="../escape", src=src, polling=fast())


def test_local_follow_run_logs_finds_the_workspace_by_its_id(home: Path) -> None:
    with pytest.raises(NotFoundError) as raised:
        local(home).follow_run_logs(run_id=RUN_ID, workspace_id="routing", polling=fast())
    assert raised.value.id == "routing"


def test_local_follow_run_logs_needs_a_workspace(home: Path) -> None:
    with pytest.raises(InvalidError):
        local(home).follow_run_logs(run_id=RUN_ID, polling=fast())
