import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    AccountMemberRole,
    Build,
    ContentFormat,
    ControlType,
    ManifestOptionType,
)
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


BUILD = sample("build", "Build")
"""A build, as the Rust SDK emits it."""

NOT_FOUND = Response(404, b"version not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_build_sends_every_parameter(server: MockServer) -> None:
    server.respond(NOT_FOUND, Response.json(BUILD))
    build = platform(server).create_build(
        workspace_id="routing",
        build_id="v1",
        name="v1",
        description="First build.",
        exist_ok=True,
    )

    assert calls(server) == ["GET /v1/applications/routing/versions/v1", "POST /v1/applications/routing/versions"]
    assert server.requests[1].json() == {"id": "v1", "name": "v1", "description": "First build."}
    assert build == Build.from_dict(BUILD)


def test_create_build_returns_the_existing_one_with_exist_ok(server: MockServer) -> None:
    server.respond(Response.json(BUILD))
    build = platform(server).create_build(workspace_id="routing", build_id="v1", exist_ok=True)
    assert calls(server) == ["GET /v1/applications/routing/versions/v1"]
    assert build.build_id == "v1"


def test_create_build_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(BUILD))
    platform(server).create_build(workspace_id="routing")

    assert calls(server) == ["POST /v1/applications/routing/versions"]
    body = server.requests[0].json()
    assert body["id"].startswith("build-")
    assert body == {"id": body["id"], "name": body["id"]}


def test_create_build_needs_an_id_for_exist_ok(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="`exist_ok` needs a `build_id`"):
        platform(server).create_build(workspace_id="routing", exist_ok=True)
    assert server.requests == []


def test_get_build(server: MockServer) -> None:
    response = copy.deepcopy(BUILD)
    response["executable"]["requirements"]["io_configuration"]["multi_file"]["output_configuration"][
        "statistics_path"
    ] = "outputs/statistics.json"
    server.respond(Response.json(response))
    build = platform(server).get_build(workspace_id="routing", build_id="v1")

    assert calls(server) == ["GET /v1/applications/routing/versions/v1"]
    assert build.build_id == "v1"
    assert build.workspace_id == "routing"
    assert build.name == "v1"
    assert build.description == "First build."
    assert build.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert build.updated_at == datetime(2026, 10, 1, 12, tzinfo=UTC)

    assert build.executable is not None
    assert build.executable.executable_id == "exec-7"
    assert build.executable.user_email == "dev@example.com"
    assert build.executable.uploaded_at == datetime(2026, 10, 1, 11, 58, tzinfo=UTC)
    requirements = build.executable.requirements
    assert requirements.executable_type == "python"
    assert requirements.runtime == "ghcr.io/nextmv-io/runtime/python:3.11"
    assert requirements.entrypoint == "main.py"
    assert requirements.working_directory == "src"

    options = requirements.options
    assert options is not None
    assert options.strict is False
    assert options.validation is not None and options.validation.enforce == "all"
    assert options.format is not None and options.format.template == ["-{{name}}", "{{value}}"]
    duration, details = options.items
    assert duration.name == "duration"
    assert duration.option_type is ManifestOptionType.INT
    assert duration.required is False
    assert duration.default == 30
    assert duration.additional_attributes == {"max": 300, "min": 1, "step": 10}
    assert duration.ui is not None
    assert duration.ui.control_type is ControlType.SLIDER
    assert duration.ui.display_name == "Duration"
    assert duration.ui.hidden_from is None
    assert details.description == ""
    assert details.option_type is ManifestOptionType.BOOL
    assert details.required is True
    assert details.default is None
    assert details.ui is not None
    assert details.ui.control_type is ControlType.TOGGLE
    assert details.ui.hidden_from == [AccountMemberRole.OPERATOR]

    io = requirements.io_configuration
    assert io is not None
    assert io.format is ContentFormat.MULTI_FILE
    assert io.multi_file is not None
    assert io.multi_file.input_path == "inputs"
    output = io.multi_file.output_configuration
    assert output is not None
    assert (output.metrics_path, output.assets_path, output.solutions_path) == (
        "outputs/metrics.json",
        "outputs/assets.json",
        "outputs/solutions",
    )
    assert build == Build.from_dict(BUILD)


def test_get_build_reads_unknown_enum_values_and_a_build_without_a_binary(server: MockServer) -> None:
    unknown = copy.deepcopy(BUILD)
    option = unknown["executable"]["requirements"]["options"]["items"][1]
    option["option_type"] = "date"
    option["ui"] = {"control_type": "calendar", "hidden_from": ["auditor"]}
    unknown["executable"]["requirements"]["io_configuration"]["format"] = "csv-archive"
    bare = {key: value for key, value in BUILD.items() if key != "executable"}
    server.respond(Response.json(unknown), Response.json(bare))
    root = platform(server)

    build = root.get_build(workspace_id="routing", build_id="v1")
    assert build.executable is not None
    requirements = build.executable.requirements
    assert requirements.options is not None
    option_read = requirements.options.items[1]
    assert option_read.option_type is ManifestOptionType.UNKNOWN
    assert option_read.ui is not None
    assert option_read.ui.control_type is ControlType.UNKNOWN
    assert option_read.ui.hidden_from == [AccountMemberRole.UNKNOWN]
    assert requirements.io_configuration is not None
    assert requirements.io_configuration.format is ContentFormat.UNKNOWN

    assert root.get_build(workspace_id="routing", build_id="v1").executable is None


def test_get_build_raises_the_status_of_a_missing_build(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_build(workspace_id="routing", build_id="missing")
    assert caught.value.status == 404


def test_build_exists(server: MockServer) -> None:
    server.respond(Response.json(BUILD), NOT_FOUND)
    root = platform(server)
    assert root.build_exists(workspace_id="routing", build_id="v1") is True
    assert root.build_exists(workspace_id="routing", build_id="missing") is False
    assert calls(server) == [
        "GET /v1/applications/routing/versions/v1",
        "GET /v1/applications/routing/versions/missing",
    ]


def test_list_builds(server: MockServer) -> None:
    second = {**BUILD, "id": "v2", "name": "v2"}
    del second["executable"]
    server.respond(Response.json({"items": [BUILD, second]}))
    builds = platform(server).list_builds(workspace_id="routing")

    assert calls(server) == ["GET /v1/applications/routing/versions"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert [build.build_id for build in builds] == ["v1", "v2"]
    assert builds[0] == Build.from_dict(BUILD)
    assert builds[1].executable is None


def test_update_build_sends_every_parameter(server: MockServer) -> None:
    current = {**BUILD, "unmodeled": {"kept": True}}
    updated = {**BUILD, "name": "First", "description": ""}
    server.respond(Response.json(current), Response.json(updated))
    build = platform(server).update_build(workspace_id="routing", build_id="v1", name="First", description="")

    assert calls(server) == ["GET /v1/applications/routing/versions/v1", "PUT /v1/applications/routing/versions/v1"]
    assert server.requests[1].json() == {**current, "name": "First", "description": ""}
    assert build.name == "First"
    assert build.description == ""


def test_update_build_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_build(workspace_id="routing", build_id="v1")
    assert server.requests == []


def test_delete_build(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_build(workspace_id="routing", build_id="v1") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/applications/routing/versions/v1"]


def test_the_sample_round_trips_through_the_model() -> None:
    build = Build.model_validate_json(json.dumps(BUILD))
    assert build.to_dict() == BUILD
    assert json.loads(build.to_json()) == BUILD


def test_build_reads_attribute_and_wire_names() -> None:
    fields = {
        "name": "v1",
        "description": "",
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
    }
    assert Build.from_dict({"build_id": "v1", "workspace_id": "routing", **fields}) == Build.from_dict(
        {"id": "v1", "application_id": "routing", **fields}
    )


def test_a_build_is_frozen() -> None:
    build = Build.from_dict(BUILD)
    with pytest.raises(ValidationError):
        build.name = "Other"
