"""The bridge's cross-cutting behavior, through the `_core` bindings and the roots.

Each noun's own tests check its methods' wiring; these check what every call shares: conversions, errors, panics,
signals, threads, callbacks and output.
"""

import asyncio
import inspect
import json
import os
import pickle
import signal
import subprocess
import sys
import sysconfig
import threading
import time
import warnings
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

import fico_sdk
from fico_sdk import (
    Client,
    ConnectError,
    DecodeError,
    FicoError,
    InvalidError,
    InvalidUrlError,
    IoError,
    ManifestError,
    NotFoundError,
    PaginationError,
    RedirectError,
    StatusError,
    WaitError,
    _core,
    errors,
)
from fico_sdk._convert import _json, _parse, _parse_any
from fico_sdk.decision import (
    DEFAULT_ENVIRONMENT_ID,
    LATEST_ENVIRONMENT_ID,
    ContentFormat,
    Format,
    FormatInput,
    InputSet,
    Local,
    ManagedInput,
    Platform,
    PollingOptions,
)
from fico_sdk.errors import ProfileProblem, ProfileProblemKind
from mock_server import MockServer, Response
from support import TOKEN, core_local, core_platform, fake_uv, platform

WORKSPACE = {"id": "routing"}
"""The smallest workspace the platform answers with."""

BUILD = {
    "id": "build-1",
    "application_id": "routing",
    "name": "Build 1",
    "description": "",
    "created_at": "2026-01-02T03:04:05Z",
    "updated_at": "2026-01-02T03:04:05Z",
}
"""A build, as the platform answers with it."""


def polling(max_tries: int | None = None) -> bytes:
    """Return `PollingOptions` that check right away and often, as JSON bytes."""
    options = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=max_tries)
    data = _json(options)
    assert data is not None
    return data


# Conversions


def test_strings_bools_and_none_reach_rust_and_json_comes_back(server: MockServer) -> None:
    server.respond(Response.json(BUILD))
    data = _core.platform_create_build(core_platform(server), "routing", "build-1", None, "", False)
    assert isinstance(data, bytes)
    assert json.loads(data)["id"] == "build-1"
    request = server.requests[-1]
    assert (request.method, request.path) == ("POST", "/v1/applications/routing/versions")
    assert request.json() == {"id": "build-1", "name": "build-1", "description": ""}
    assert request.headers["authorization"] == f"Bearer {TOKEN}"


def test_ints_and_enum_strings_reach_rust(server: MockServer) -> None:
    server.respond(Response.json({"runs": []}))
    data = _core.platform_list_runs(
        core_platform(server), "routing", "succeeded", 5, "2026-01-02T03:04:05Z", None, True, None, None
    )
    assert json.loads(data) == []
    query = server.requests[-1].query
    assert query["start"] == ["2026-01-02T03:04:05Z"]
    assert query["include_exp_runs"] == ["true"]


def test_bools_none_and_strings_come_back_natively(server: MockServer) -> None:
    root = core_platform(server, console_url="https://console.example.com/")
    server.respond(Response.json(BUILD), Response(404, b"{}"), Response(204))
    assert _core.platform_build_exists(root, "routing", "build-1") is True
    assert _core.platform_build_exists(root, "routing", "build-2") is False
    assert _core.platform_delete_build(root, "routing", "build-1") is None  # type: ignore[func-returns-value]
    assert _core.platform_run_console_url(root, "routing", "run-1") == (
        "https://console.example.com/app/routing/run/run-1?view=details"
    )
    assert _core.platform_run_console_url(core_platform(server, console_url=""), "routing", "run-1") is None


def test_paths_reach_rust_and_come_back_as_paths(tmp_path: Path, home: Path) -> None:
    manifest = _core.manifest_init(tmp_path, "python", "json", False, False)
    assert isinstance(manifest, Path)
    assert manifest == tmp_path / "workspace.yaml"
    assert manifest.is_file()
    assert _core.uv_path(home) is None
    assert _core.uv_path(None) is None


def test_a_home_of_none_is_the_default_home(home: Path) -> None:
    info = json.loads(_core.cache_info(None))
    assert Path(info["path"]).is_relative_to(home)
    assert info["num_dependencies"] == 0
    assert json.loads(_core.cache_info(home)) == info


def test_bytearrays_reach_rust_as_raw_bytes(server: MockServer) -> None:
    server.respond(Response(200))
    _core.platform_upload_data(core_platform(server), f"{server.url}/upload", None, None, None, bytearray(b"\x00\xff"))
    request = server.requests[-1]
    assert (request.method, request.path, request.body) == ("PUT", "/upload", b"\x00\xff")


def test_an_argument_of_another_type_is_a_type_error(server: MockServer) -> None:
    with pytest.raises(TypeError, match="`name` must be"):
        _core.platform_create_build(core_platform(server), "routing", None, {"not": "json bytes"}, None, False)  # type: ignore[arg-type]
    assert server.requests == []


def test_an_argument_serde_rejects_is_a_value_error(server: MockServer) -> None:
    with pytest.raises(ValueError, match="invalid `status`"):
        _core.platform_list_runs(core_platform(server), "routing", "bogus", None, None, None, None, None, None)
    assert server.requests == []


def test_models_cross_as_json_with_their_wire_names() -> None:
    managed = ManagedInput(managed_input_id="input-1", format=Format(format_input=FormatInput()))
    assert json.loads(_json(managed) or b"") == {"id": "input-1", "format": {"input": {"type": "json"}}}
    assert json.loads(_json([managed, managed]) or b"") == [json.loads(_json(managed) or b"")] * 2
    assert json.loads(_json({"free": None}) or b"") == {"free": None}
    assert _json(None) is None
    data = json.dumps(
        {
            "id": "set-1",
            "app_id": "routing",
            "name": "Set",
            "description": "",
            "input_ids": [],
            "inputs": [{"id": "input-1", "format": {"input": {"type": "multi-file"}}}],
            "created_at": "2026-01-02T03:04:05Z",
            "updated_at": "2026-01-02T03:04:05.123456789Z",
        }
    ).encode()
    input_set = _parse(InputSet, data)
    assert input_set.workspace_id == "routing"
    assert input_set.inputs[0].format is not None
    assert input_set.inputs[0].format.format_input.input_type is ContentFormat.MULTI_FILE
    assert input_set.to_dict()["app_id"] == "routing"
    assert _parse(list[ManagedInput], b'[{"id": "input-1"}]')[0].managed_input_id == "input-1"
    assert _parse_any(b'{"a": [1, null]}') == {"a": [1, None]}


# Errors


def test_a_status_error_has_the_status_url_and_body(server: MockServer) -> None:
    server.respond(Response(404, b'{"error": "not found"}'))
    with pytest.raises(StatusError) as caught:
        _core.platform_get_build(core_platform(server), "routing", "build-1")
    error = caught.value
    assert isinstance(error, FicoError)
    assert not isinstance(error, LookupError)
    assert error.status == 404
    assert error.url == f"{server.url}/v1/applications/routing/versions/build-1"
    assert error.body == '{"error": "not found"}'
    assert "status code 404" in str(error)


def test_an_invalid_argument_is_an_invalid_error() -> None:
    with pytest.raises(InvalidError) as caught:
        _core.platform_get_build(Platform(client=Client(base_url="http://127.0.0.1:9"))._inner, "", "build-1")
    assert isinstance(caught.value, ValueError)
    assert caught.value.reason


def test_an_unusable_url_is_an_invalid_url_error() -> None:
    with pytest.raises(InvalidUrlError) as caught:
        Client(base_url="not a url")
    assert caught.value.url == "not a url"
    assert isinstance(caught.value, ValueError)


def test_a_refused_connection_is_a_connect_error_with_its_cause() -> None:
    root = Platform(client=Client(base_url="http://127.0.0.1:9"))._inner
    with pytest.raises(ConnectError) as caught:
        _core.platform_get_build(root, "routing", "build-1")
    assert isinstance(caught.value, ConnectionError)
    assert caught.value.url == "http://127.0.0.1:9/v1/applications/routing/versions/build-1"
    assert isinstance(caught.value.__cause__, FicoError)


def test_a_redirect_to_another_origin_is_a_redirect_error(server: MockServer) -> None:
    server.respond(Response(302, headers={"Location": "http://127.0.0.1:9/elsewhere?token=x"}))
    with pytest.raises(RedirectError) as caught:
        _core.platform_get_build(core_platform(server), "routing", "build-1")
    assert (caught.value.status, caught.value.location) == (302, "http://127.0.0.1:9/elsewhere?token=x")
    assert "token=x" not in str(caught.value)


def test_an_answer_that_is_not_json_is_a_decode_error_with_its_cause(server: MockServer) -> None:
    server.respond(Response(200, b"not json"))
    with pytest.raises(DecodeError) as caught:
        _core.platform_get_build(core_platform(server), "routing", "build-1")
    assert caught.value.url.endswith("/versions/build-1")
    cause = caught.value.__cause__
    assert isinstance(cause, FicoError)
    assert type(cause) is FicoError
    assert str(cause)


def test_a_malformed_page_is_a_pagination_error(server: MockServer) -> None:
    server.respond(Response.json({"items": "not a list"}))
    with pytest.raises(PaginationError) as caught:
        _core.platform_list_workspaces(core_platform(server))
    assert caught.value.reason


def test_an_unreadable_file_is_an_io_error(tmp_path: Path) -> None:
    missing = tmp_path / "missing"
    with pytest.raises(IoError) as caught:
        _core.manifest_validate(missing)
    error = caught.value
    assert isinstance(error, OSError)
    assert error.path.is_relative_to(missing)
    assert error.filename == os.fspath(error.path)
    assert isinstance(error.errno, int)
    assert str(error).startswith("could not access")


def test_an_invalid_manifest_is_a_manifest_error(tmp_path: Path) -> None:
    (tmp_path / "workspace.yaml").write_text("type: [not, a, type]\n")
    with pytest.raises(ManifestError) as caught:
        _core.manifest_validate(tmp_path)
    assert caught.value.path == tmp_path / "workspace.yaml"
    assert caught.value.reason


def test_a_missing_local_resource_is_a_not_found_error(home: Path) -> None:
    with pytest.raises(NotFoundError) as caught:
        _core.local_get_workspace(core_local(home), "missing", None)
    assert isinstance(caught.value, LookupError)
    assert (caught.value.kind, caught.value.id) == ("local workspace", "missing")


def test_polling_that_runs_out_is_a_wait_error(server: MockServer) -> None:
    server.default(Response.json(WORKSPACE))
    with pytest.raises(WaitError) as caught:
        _core.platform_delete_workspace(core_platform(server), "routing", polling(max_tries=2))
    assert isinstance(caught.value, TimeoutError)
    assert caught.value.reason


# Panics


@pytest.mark.parametrize("in_runtime", [True, False])
def test_a_panic_is_a_fico_error(in_runtime: bool) -> None:
    with pytest.raises(FicoError, match="internal error in the FICO SDK: boom") as caught:
        _core._testing.panic("boom", in_runtime)
    assert type(caught.value) is FicoError


def test_calls_work_after_a_panic(server: MockServer) -> None:
    with pytest.raises(FicoError):
        _core._testing.panic("boom", True)
    server.respond(Response.json({"items": []}))
    assert json.loads(_core.platform_list_builds(core_platform(server), "routing")) == []


# Signals and threads


def _interrupt_after(seconds: float) -> threading.Timer:
    """Raise SIGINT in this process after `seconds`, as a Ctrl-C in its terminal does."""
    timer = threading.Timer(seconds, signal.raise_signal, (signal.SIGINT,))
    timer.start()
    return timer


def test_ctrl_c_cancels_a_blocked_call(server: MockServer) -> None:
    server.default(Response.json(WORKSPACE))
    timer = _interrupt_after(0.3)
    started = time.monotonic()
    with pytest.raises(KeyboardInterrupt):
        _core.platform_delete_workspace(core_platform(server), "routing", polling())
    timer.join()
    assert time.monotonic() - started < 5
    # The call was dropped, so polling stops.
    time.sleep(0.2)
    seen = len(server.requests)
    time.sleep(0.3)
    assert len(server.requests) == seen


def test_a_call_on_the_main_thread_wakes_to_run_signal_handlers() -> None:
    ran: list[float] = []
    previous = signal.signal(signal.SIGINT, lambda *_: ran.append(time.monotonic()))
    try:
        started = time.monotonic()
        timer = _interrupt_after(0.2)
        _core._testing.sleep(1.5)
        timer.join()
    finally:
        signal.signal(signal.SIGINT, previous)
    # The handler ran while the call was still blocked, not after it returned.
    assert ran
    assert ran[0] - started < 1.2


def test_a_call_on_another_thread_is_never_woken_by_a_timer() -> None:
    before = _core._testing.wakeups()
    thread = threading.Thread(target=_core._testing.sleep, args=(0.3,))
    thread.start()
    thread.join()
    assert _core._testing.wakeups() == before


def test_a_call_through_asyncio_to_thread_does_not_block_the_event_loop() -> None:
    async def main() -> int:
        ticks = 0

        async def tick() -> None:
            nonlocal ticks
            while True:
                ticks += 1
                await asyncio.sleep(0.01)

        ticker = asyncio.create_task(tick())
        await asyncio.to_thread(_core._testing.sleep, 0.3)
        ticker.cancel()
        return ticks

    assert asyncio.run(main()) >= 10


def test_calls_from_many_threads_at_once_work(server: MockServer) -> None:
    server.default(Response.json({"items": [WORKSPACE]}))
    root = core_platform(server)

    def call(_: int) -> int:
        return len(json.loads(_core.platform_list_workspaces(root)))

    with ThreadPoolExecutor(max_workers=16) as pool:
        assert list(pool.map(call, range(128))) == [1] * 128
    assert len(server.requests) == 128


def test_calls_block_with_the_interpreter_released() -> None:
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: _core._testing.sleep(0.3), range(8)))
    assert time.monotonic() - started < 2


@pytest.mark.skipif(
    sys.platform != "linux",
    reason="needs fork; on macOS, a child forked from a process that used libdispatch, as Rust's threads do, "
    "can't use it, so Python starts processes with spawn there",
)
def test_a_forked_child_starts_its_own_runtime() -> None:
    _core._testing.sleep(0.01)
    with warnings.catch_warnings():
        # Python warns that forking a process with threads may deadlock;
        # the bridge starts a new runtime in the child, which is what this
        # checks.
        warnings.simplefilter("ignore", DeprecationWarning)
        pid = os.fork()
    if pid == 0:  # pragma: no cover - the child
        try:
            _core._testing.sleep(0.01)
        except BaseException:
            os._exit(1)
        os._exit(0)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        done, status = os.waitpid(pid, os.WNOHANG)
        if done:
            assert os.waitstatus_to_exitcode(status) == 0
            return
        time.sleep(0.05)
    os.kill(pid, signal.SIGKILL)
    pytest.fail("the forked child did not finish")


@pytest.mark.skipif(not sysconfig.get_config_var("Py_GIL_DISABLED"), reason="needs the free-threaded build")
def test_the_bridge_keeps_the_gil_off_on_the_free_threaded_build() -> None:
    _core._testing.sleep(0.01)
    assert not sys._is_gil_enabled()  # type: ignore[attr-defined,unused-ignore]


# Callbacks


def test_callbacks_run_on_the_calling_thread_in_order() -> None:
    seen: list[tuple[int, int]] = []
    assert _core._testing.emit(5, 0.001, lambda event: seen.append((event, threading.get_ident()))) == 5
    assert seen == [(event, threading.get_ident()) for event in range(5)]


def test_callbacks_run_on_the_calling_worker_thread() -> None:
    seen: list[int] = []
    worker: list[int] = []

    def run() -> None:
        worker.append(threading.get_ident())
        _core._testing.emit(3, 0.001, lambda _: seen.append(threading.get_ident()))

    thread = threading.Thread(target=run)
    thread.start()
    thread.join()
    assert seen == worker * 3


def test_a_callback_may_call_the_sdk(server: MockServer) -> None:
    server.default(Response.json({"items": []}))
    root = core_platform(server)
    results: list[object] = []
    _core._testing.emit(3, 0.0, lambda _: results.append(json.loads(_core.platform_list_builds(root, "routing"))))
    assert results == [[], [], []]


def test_an_exception_in_a_callback_cancels_the_call() -> None:
    class Stop(Exception):
        pass

    def callback(event: int) -> None:
        if event == 2:
            raise Stop

    before = _core._testing.emits_cancelled()
    with pytest.raises(Stop):
        _core._testing.emit(100, 0.01, callback)
    _wait_for(lambda: _core._testing.emits_cancelled() == before + 1)


def _wait_for(condition: Callable[[], bool], seconds: float = 5) -> None:
    """Wait until `condition` holds, for at most `seconds`."""
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "the condition never held"
        time.sleep(0.01)


# Output and secrets


def test_nothing_is_printed(server: MockServer, home: Path, capfd: pytest.CaptureFixture[str]) -> None:
    root = core_platform(server)
    server.respond(Response.json({"items": []}), Response(500, b"oops"), Response(200, b"not json"))
    _core.platform_list_builds(root, "routing")
    for call in (
        lambda: _core.platform_get_build(root, "routing", "build-1"),
        lambda: _core.platform_get_build(root, "routing", "build-1"),
        lambda: _core._testing.panic("boom", True),
        lambda: _core._testing.panic("boom", False),
        lambda: _core.local_get_workspace(core_local(home), "missing", None),
    ):
        with pytest.raises(FicoError):
            call()
    _core._testing.emit(2, 0.0, lambda _: None)
    assert capfd.readouterr() == ("", "")


def test_reprs_and_errors_never_show_the_token(server: MockServer) -> None:
    client = Client(base_url=server.url, bearer_token=TOKEN)
    assert TOKEN not in repr(client)
    assert TOKEN not in repr(platform(server))
    assert TOKEN not in repr(client._inner)
    server.respond(Response(401, b'{"error": "unauthorized"}'))
    with pytest.raises(StatusError) as caught:
        _core.platform_get_build(core_platform(server), "routing", "build-1")
    assert TOKEN not in str(caught.value)
    assert TOKEN not in repr(caught.value)


# Roots


def test_platform_takes_its_home_uv_and_console_url(server: MockServer, tmp_path: Path) -> None:
    root = Platform(
        client=Client(base_url=server.url),
        home=tmp_path,
        uv=fake_uv(tmp_path),
        console_url="https://console.example.com",
    )._inner
    assert _core.platform_workspace_console_url(root, "routing") == "https://console.example.com/app/routing/runs"


def test_local_works_in_its_home(home: Path, tmp_path: Path) -> None:
    assert json.loads(_core.local_list_workspaces(Local(home=home, uv=fake_uv(tmp_path), detached=False)._inner)) == []
    assert json.loads(_core.local_list_workspaces(Local()._inner)) == []
    assert json.loads(_core.local_list_workspaces(Local(home=home)._inner)) == []


def test_the_executor_reports_a_bad_run_on_stderr_and_exits_with_1(home: Path) -> None:
    executor = subprocess.run(
        [sys.executable, "-P", "-m", "fico_sdk.decision._executor"],
        input="not a run",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert executor.returncode == 1
    assert executor.stdout == ""
    assert "not a local run" in executor.stderr


def test_the_constants_are_the_rust_sdk_s() -> None:
    assert (DEFAULT_ENVIRONMENT_ID, LATEST_ENVIRONMENT_ID) == ("default", "latest")
    assert fico_sdk.RUST_SDK_VERSION == _core.RUST_SDK_VERSION
    assert _core.UV_VERSION
    assert _core.UV_ENV == "FICO_UV"


# Pickling


@pytest.mark.parametrize("name", errors.__all__)
def test_errors_survive_pickling(name: str) -> None:
    cls = getattr(errors, name)
    if not (isinstance(cls, type) and issubclass(cls, FicoError)):
        pytest.skip("not an error class")
    arguments = {
        "message": "boom",
        "url": "http://x",
        "reason": "why",
        "name": "X-Header",
        "after": 1.5,
        "status": 404,
        "body": "{}",
        "location": "http://y",
        "path": "/tmp/x",
        "errno": 2,
        "strerror": "No such file",
        "program": "uv",
        "stderr": "bad",
        "kind": "run",
        "id": "r1",
        "session": "default",
        "profile": "p",
        "problem": ProfileProblem(kind=ProfileProblemKind.UNKNOWN),
    }
    parameters = inspect.signature(cls.__init__).parameters
    kwargs = {key: value for key, value in arguments.items() if key in parameters}
    error = cls(**kwargs)  # type: ignore[arg-type]
    clone = pickle.loads(pickle.dumps(error))
    assert type(clone) is cls
    assert clone.args == error.args
    assert vars(clone) == vars(error)
    if isinstance(error, OSError) and isinstance(clone, OSError):
        assert (clone.errno, clone.strerror, clone.filename) == (error.errno, error.strerror, error.filename)
