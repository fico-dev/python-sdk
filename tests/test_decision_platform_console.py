from fico_sdk.decision import DEFAULT_CONSOLE_URL
from mock_server import MockServer
from support import platform


def test_the_default_console_url() -> None:
    assert DEFAULT_CONSOLE_URL is not None
    assert DEFAULT_CONSOLE_URL.startswith("https://")
    assert not DEFAULT_CONSOLE_URL.endswith("/")


def test_run_console_url(server: MockServer) -> None:
    root = platform(server, console_url="https://console.example.com/")
    assert (
        root.run_console_url(workspace_id="routing", run_id="run-1")
        == "https://console.example.com/app/routing/run/run-1?view=details"
    )
    # Each ID is percent-encoded, as in request paths.
    assert (
        root.run_console_url(workspace_id="my routing", run_id="run#1")
        == "https://console.example.com/app/my%20routing/run/run%231?view=details"
    )
    assert server.requests == []


def test_workspace_console_url(server: MockServer) -> None:
    root = platform(server, console_url="https://console.example.com")
    assert root.workspace_console_url(workspace_id="routing") == "https://console.example.com/app/routing/runs"
    assert server.requests == []


def test_console_urls_start_from_the_default_console(server: MockServer) -> None:
    root = platform(server)
    assert root.workspace_console_url(workspace_id="routing") == f"{DEFAULT_CONSOLE_URL}/app/routing/runs"
    assert (
        root.run_console_url(workspace_id="routing", run_id="run-1")
        == f"{DEFAULT_CONSOLE_URL}/app/routing/run/run-1?view=details"
    )


def test_console_urls_are_none_without_a_console(server: MockServer) -> None:
    root = platform(server, console_url="")
    assert root.run_console_url(workspace_id="routing", run_id="run-1") is None
    assert root.workspace_console_url(workspace_id="routing") is None


def test_console_urls_are_none_for_ids_that_would_change_the_path(server: MockServer) -> None:
    root = platform(server)
    for workspace_id in ("", ".", "..", "a/b", "a\\b"):
        assert root.workspace_console_url(workspace_id=workspace_id) is None
        assert root.run_console_url(workspace_id=workspace_id, run_id="run-1") is None
    assert root.run_console_url(workspace_id="routing", run_id="../run-1") is None
