import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    BuildExecutable,
    ContentFormat,
    PollingOptions,
    Workspace,
    WorkspaceLink,
    WorkspaceSettings,
    WorkspaceType,
)
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


WORKSPACE = sample("workspace", "Workspace")
"""A workspace, as the Rust SDK emits it."""

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that checks right away and often."""

NOT_FOUND = Response(404, b"application not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_workspace_sends_every_parameter(server: MockServer) -> None:
    server.respond(NOT_FOUND, Response.json(WORKSPACE))
    workspace = platform(server).create_workspace(
        workspace_id="routing",
        name="Routing",
        description="Plans delivery routes.",
        is_workflow=False,
        default_environment_id="prod",
        default_experiment_environment="staging",
        exist_ok=True,
    )

    assert calls(server) == ["GET /v1/applications/routing", "POST /v1/applications"]
    assert server.requests[1].json() == {
        "id": "routing",
        "name": "Routing",
        "description": "Plans delivery routes.",
        "is_pipeline": False,
        "default_instance": "prod",
        "default_experiment_instance": "staging",
    }
    assert workspace == Workspace.from_dict(WORKSPACE)


def test_create_workspace_returns_the_existing_one_with_exist_ok(server: MockServer) -> None:
    server.respond(Response.json(WORKSPACE))
    workspace = platform(server).create_workspace(workspace_id="routing", exist_ok=True)
    assert calls(server) == ["GET /v1/applications/routing"]
    assert workspace.workspace_id == "routing"


def test_create_workspace_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(WORKSPACE))
    platform(server).create_workspace()

    assert calls(server) == ["POST /v1/applications"]
    body = server.requests[0].json()
    assert body["id"].startswith("workspace-")
    assert body == {"id": body["id"], "name": body["id"]}


def test_create_workspace_needs_an_id_for_exist_ok(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="`exist_ok` needs a `workspace_id`"):
        platform(server).create_workspace(exist_ok=True)
    assert server.requests == []


@pytest.mark.parametrize("field", ["default_environment_id", "default_experiment_environment"])
def test_create_workspace_rejects_the_reserved_default_environment(server: MockServer, field: str) -> None:
    kwargs: dict[str, Any] = {field: "default"}
    with pytest.raises(InvalidError):
        platform(server).create_workspace(workspace_id="routing", **kwargs)
    assert server.requests == []


def test_get_workspace(server: MockServer) -> None:
    server.respond(Response.json({**WORKSPACE, "dev_uri": ""}))
    workspace = platform(server).get_workspace(workspace_id="routing")

    assert calls(server) == ["GET /v1/applications/routing"]
    assert workspace.workspace_id == "routing"
    assert workspace.name == "Routing"
    assert workspace.workspace_type is WorkspaceType.CUSTOM
    assert workspace.default_environment_id == "prod"
    assert workspace.default_experiment_environment == "staging"
    assert workspace.subscription_id == ""
    assert workspace.locked is False
    assert workspace.deletion_status is None
    assert workspace.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert workspace.updated_at == datetime(2026, 10, 2, 8, 30, tzinfo=UTC)
    executable = workspace.active_executable
    assert isinstance(executable, BuildExecutable)
    assert executable.executable_id == "exec-7"
    assert executable.uploaded_at == datetime(2026, 10, 1, 11, 58, tzinfo=UTC)
    assert executable.requirements.io_configuration is not None
    assert executable.requirements.io_configuration.format is ContentFormat.JSON
    assert workspace.settings == WorkspaceSettings(
        links=[WorkspaceLink(label="Docs", url="https://example.com/docs", tags=["docs"])]
    )


def test_get_workspace_reads_a_minimal_workspace_and_an_unknown_type(server: MockServer) -> None:
    server.respond(Response.json({"id": "routing", "type": "new-kind"}))
    workspace = platform(server).get_workspace(workspace_id="routing")
    assert workspace.workspace_type is WorkspaceType.UNKNOWN
    assert workspace.name is None
    assert workspace.locked is False
    assert workspace.to_dict() == {"id": "routing", "type": "unknown", "locked": False}


def test_get_workspace_raises_the_status_of_a_missing_workspace(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_workspace(workspace_id="missing")
    assert caught.value.status == 404


def test_workspace_exists(server: MockServer) -> None:
    server.respond(Response.json(WORKSPACE), NOT_FOUND)
    root = platform(server)
    assert root.workspace_exists(workspace_id="routing") is True
    assert root.workspace_exists(workspace_id="missing") is False
    assert calls(server) == ["GET /v1/applications/routing", "GET /v1/applications/missing"]


def test_list_workspaces(server: MockServer) -> None:
    server.respond(Response.json({"items": [WORKSPACE, {"id": "scheduling"}]}))
    workspaces = platform(server).list_workspaces()

    assert calls(server) == ["GET /v1/applications"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert [workspace.workspace_id for workspace in workspaces] == ["routing", "scheduling"]
    assert workspaces[0] == Workspace.from_dict(WORKSPACE)


def test_update_workspace_sends_every_parameter(server: MockServer) -> None:
    current = {**WORKSPACE, "dev_uri": "", "locked": False}
    updated = {
        **WORKSPACE,
        "name": "Fleet routing",
        "description": "",
        "default_instance": "canary",
        "default_experiment_instance": "trial",
        "settings": {"links": []},
    }
    server.respond(Response.json(current), Response.json(updated), Response.json({**updated, "locked": True}))
    workspace = platform(server).update_workspace(
        workspace_id="routing",
        name="Fleet routing",
        description="",
        default_environment_id="canary",
        default_experiment_environment="trial",
        settings=WorkspaceSettings(links=[WorkspaceLink(label="Board", url="https://example.com/board")]),
        locked=True,
    )

    assert calls(server) == [
        "GET /v1/applications/routing",
        "PUT /v1/applications/routing",
        "PUT /v1/applications/routing/lock",
    ]
    assert server.requests[1].json() == {
        **current,
        "name": "Fleet routing",
        "description": "",
        "default_instance": "canary",
        "default_experiment_instance": "trial",
        "settings": {"links": [{"label": "Board", "url": "https://example.com/board", "description": ""}]},
    }
    assert server.requests[2].json() == {"locked": True}
    assert workspace.name == "Fleet routing"
    assert workspace.locked is True


def test_update_workspace_only_locks_with_locked_alone(server: MockServer) -> None:
    server.respond(Response.json({**WORKSPACE, "locked": True}))
    workspace = platform(server).update_workspace(workspace_id="routing", locked=True)
    assert calls(server) == ["PUT /v1/applications/routing/lock"]
    assert server.requests[0].json() == {"locked": True}
    assert workspace.locked is True


def test_update_workspace_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_workspace(workspace_id="routing")
    assert server.requests == []


@pytest.mark.parametrize("field", ["default_environment_id", "default_experiment_environment"])
def test_update_workspace_rejects_the_reserved_default_environment(server: MockServer, field: str) -> None:
    kwargs: dict[str, Any] = {field: "default"}
    with pytest.raises(InvalidError):
        platform(server).update_workspace(workspace_id="routing", **kwargs)
    assert server.requests == []


def test_delete_workspace(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_workspace(workspace_id="routing") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/applications/routing"]


def test_delete_workspace_polls_until_the_workspace_is_gone(server: MockServer) -> None:
    deleting = {**WORKSPACE, "deletion_status": "App deletion in progress"}
    server.respond(Response(204), Response.json(deleting), NOT_FOUND)
    platform(server).delete_workspace(workspace_id="routing", polling=FAST)
    assert calls(server) == [
        "DELETE /v1/applications/routing",
        "GET /v1/applications/routing",
        "GET /v1/applications/routing",
    ]


def test_delete_workspace_raises_a_failed_delete(server: MockServer) -> None:
    failed = {**WORKSPACE, "deletion_status": "App deletion failed"}
    server.respond(Response(204))
    server.default(Response.json(failed))
    with pytest.raises(WaitError, match="App deletion failed"):
        platform(server).delete_workspace(workspace_id="routing", polling=FAST)


def test_the_sample_round_trips_through_the_model() -> None:
    workspace = Workspace.model_validate_json(json.dumps(WORKSPACE))
    assert workspace.to_dict() == WORKSPACE
    assert json.loads(workspace.to_json()) == WORKSPACE


def test_workspace_reads_attribute_and_wire_names() -> None:
    by_name = Workspace(
        workspace_id="routing",
        workspace_type=WorkspaceType.PIPELINE,
        default_environment_id="prod",
        default_experiment_environment="staging",
    )
    by_alias = Workspace.from_dict(
        {"id": "routing", "type": "pipeline", "default_instance": "prod", "default_experiment_instance": "staging"}
    )
    assert by_name == by_alias
    assert by_name.to_dict() == {
        "id": "routing",
        "type": "pipeline",
        "default_instance": "prod",
        "default_experiment_instance": "staging",
        "locked": False,
    }


def test_a_workspace_is_frozen_and_its_settings_are_not() -> None:
    workspace = Workspace.from_dict(WORKSPACE)
    with pytest.raises(ValidationError):
        workspace.name = "Other"
    settings = WorkspaceSettings()
    settings.links.append(WorkspaceLink(label="Docs", url="https://example.com/docs"))
    assert WorkspaceSettings().links == []
    assert settings.to_dict() == {"links": [{"label": "Docs", "url": "https://example.com/docs", "description": ""}]}


def test_a_link_writes_its_tags_only_when_it_has_some() -> None:
    assert WorkspaceLink(label="Docs").to_dict() == {"label": "Docs", "url": "", "description": ""}
    assert WorkspaceLink(label="Docs", tags=["docs"]).to_dict()["tags"] == ["docs"]
    assert WorkspaceLink.from_dict({}) == WorkspaceLink()
