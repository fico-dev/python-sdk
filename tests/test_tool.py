"""Tests of `fico_sdk.tool`: the catalog, its hints, and `Tool.call` against the mock server."""

import pickle
from pathlib import Path

import pytest

import support
from fico_sdk import FicoError, InvalidError, StatusError, _core
from fico_sdk.tool import Tool, ToolError, ToolErrorKind, tools
from mock_server import MockServer, Response


def tool(name: str) -> Tool:
    """Return the catalog's tool named `name`."""
    return next(tool for tool in tools() if tool.name == name)


def test_tools_lists_the_whole_catalog() -> None:
    catalog = tools()
    names = [tool.name for tool in catalog]
    assert len(catalog) == 119
    assert len(set(names)) == len(names)
    for each in catalog:
        assert isinstance(each, Tool)
        assert each.name.startswith("decision_")
        assert each.description
        schema = each.input_schema
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False


def test_a_tool_has_its_fields() -> None:
    workspace_get = tool("decision_platform_workspace_get")
    assert workspace_get.title is None
    assert workspace_get.description == "Gets a workspace."
    assert workspace_get.input_schema == {
        "type": "object",
        "properties": {"workspace_id": {"type": "string", "description": "ID of the workspace."}},
        "required": ["workspace_id"],
        "additionalProperties": False,
    }
    assert repr(workspace_get) == "Tool(name='decision_platform_workspace_get')"


def test_each_access_to_the_schema_returns_a_new_dict() -> None:
    workspace_get = tool("decision_platform_workspace_get")
    workspace_get.input_schema["required"].append("name")
    assert workspace_get.input_schema["required"] == ["workspace_id"]


@pytest.mark.parametrize(
    ("name", "local_only", "read_only", "read_only_in_remote_mode", "destructive"),
    [
        ("decision_platform_workspace_get", False, True, True, False),
        ("decision_platform_workspace_create", False, False, False, False),
        ("decision_platform_workspace_delete", False, False, False, True),
        # It writes a multi-file output only through `Local`, which remote mode doesn't have.
        ("decision_platform_run_get", False, False, True, True),
        ("decision_local_workspace_list", True, True, True, False),
        ("decision_local_run_create", True, False, False, False),
    ],
)
def test_a_tool_has_its_hints(
    name: str, local_only: bool, read_only: bool, read_only_in_remote_mode: bool, destructive: bool
) -> None:
    each = tool(name)
    assert each.is_local_only is local_only
    assert each.is_read_only is read_only
    assert each.is_read_only_in_remote_mode is read_only_in_remote_mode
    assert each.is_destructive is destructive


def test_a_tool_cannot_be_built_directly() -> None:
    with pytest.raises(TypeError, match="tools()"):
        Tool()


def test_call_runs_the_operation_on_the_platform(server: MockServer) -> None:
    server.respond(Response.json({"id": "routing", "name": "Routing"}))
    result = tool("decision_platform_workspace_get").call(
        arguments={"workspace_id": "routing"},
        platform=support.platform(server),
    )
    assert result["id"] == "routing"
    assert result["name"] == "Routing"
    [request] = server.requests
    assert request.method == "GET"
    assert request.path == "/v1/applications/routing"
    assert request.headers["authorization"] == f"Bearer {support.TOKEN}"


def test_call_returns_a_result_that_is_not_an_object(server: MockServer) -> None:
    server.respond(Response.json({"id": "routing"}))
    exists = tool("decision_platform_workspace_exists").call(
        arguments={"workspace_id": "routing"},
        platform=support.platform(server),
    )
    assert exists is True


def test_call_raises_the_class_of_the_operations_error(server: MockServer) -> None:
    with pytest.raises(StatusError) as caught:
        tool("decision_platform_workspace_get").call(
            arguments={"workspace_id": "missing"},
            platform=support.platform(server),
        )
    assert caught.value.status == 404


def test_call_needs_the_platform_for_a_platform_tool() -> None:
    with pytest.raises(InvalidError, match="needs the platform"):
        tool("decision_platform_workspace_get").call(arguments={"workspace_id": "routing"})


def test_call_needs_local_for_a_local_tool(home: Path) -> None:
    local_list = tool("decision_local_workspace_list")
    assert local_list.call(arguments={}, local=support.local(home)) == []
    with pytest.raises(InvalidError, match="only available in local mode"):
        local_list.call(arguments={})


def test_call_rejects_an_unknown_argument() -> None:
    with pytest.raises(ToolError) as caught:
        tool("decision_platform_workspace_get").call(arguments={"workspace_id": "routing", "name": "Routing"})
    error = caught.value
    assert isinstance(error, FicoError)
    assert error.kind is ToolErrorKind.INVALID_ARGUMENTS
    assert "unknown field `name`" in error.reason
    assert str(error) == f"invalid arguments: {error.reason}"


def test_call_reads_none_as_no_arguments() -> None:
    with pytest.raises(ToolError, match="missing field `workspace_id`") as caught:
        tool("decision_platform_workspace_get").call(arguments=None)
    assert caught.value.kind is ToolErrorKind.INVALID_ARGUMENTS


@pytest.mark.parametrize(
    ("kind", "message"),
    [
        (ToolErrorKind.INVALID_ARGUMENTS, "invalid arguments: boom"),
        (ToolErrorKind.PANICKED, "the tool panicked: boom"),
    ],
)
def test_tool_errors_have_their_kind_and_reason(kind: ToolErrorKind, message: str) -> None:
    with pytest.raises(ToolError) as caught:
        _core._testing.tool_error(kind.value, "boom")
    error = caught.value
    assert error.kind is kind
    assert error.reason == "boom"
    assert str(error) == message


def test_tool_errors_pickle_with_their_attributes() -> None:
    error = ToolError(message="the tool panicked: boom", kind=ToolErrorKind.PANICKED, reason="boom")
    copy = pickle.loads(pickle.dumps(error))
    assert type(copy) is ToolError
    assert str(copy) == "the tool panicked: boom"
    assert copy.kind is ToolErrorKind.PANICKED
    assert copy.reason == "boom"
