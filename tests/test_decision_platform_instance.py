import copy
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    DEFAULT_INSTANCE_ID,
    ContentFormat,
    Format,
    FormatInput,
    Instance,
    InstanceConfiguration,
    RunQueuing,
)
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


INSTANCE = sample("instance", "Instance")
"""An instance, as the Rust SDK emits it."""

NOT_FOUND = Response(404, b"instance not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def configuration() -> InstanceConfiguration:
    """Return the configuration of `INSTANCE`, built field by field."""
    return InstanceConfiguration(
        execution_class="6c9500mb870s",
        format=Format(format_input=FormatInput(input_type=ContentFormat.JSON)),
        options={"solve.duration": "10s", "solve.iterations": "50"},
        secrets_collection_id="routing-secrets",
        queuing=RunQueuing(priority=6, disabled=False),
    )


def test_create_instance_sends_every_parameter(server: MockServer) -> None:
    server.respond(NOT_FOUND, Response.json(INSTANCE))
    instance = platform(server).create_instance(
        workspace_id="routing",
        build_id="v1",
        instance_id="prod",
        name="Production",
        description="Plans the daily routes.",
        configuration=configuration(),
        exist_ok=True,
    )

    assert calls(server) == ["GET /v1/applications/routing/instances/prod", "POST /v1/applications/routing/instances"]
    assert server.requests[1].json() == {
        "id": "prod",
        "name": "Production",
        "version_id": "v1",
        "description": "Plans the daily routes.",
        "configuration": INSTANCE["configuration"],
    }
    assert instance == Instance.from_dict(INSTANCE)


def test_create_instance_returns_the_existing_one_with_exist_ok(server: MockServer) -> None:
    server.respond(Response.json(INSTANCE))
    instance = platform(server).create_instance(
        workspace_id="routing", build_id="v1", instance_id="prod", exist_ok=True
    )
    assert calls(server) == ["GET /v1/applications/routing/instances/prod"]
    assert instance.instance_id == "prod"


def test_create_instance_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(INSTANCE))
    platform(server).create_instance(workspace_id="routing", build_id="v1")

    assert calls(server) == ["POST /v1/applications/routing/instances"]
    body = server.requests[0].json()
    assert body["id"].startswith("instance-")
    assert body == {"id": body["id"], "name": body["id"], "version_id": "v1"}


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"instance_id": DEFAULT_INSTANCE_ID}, "`default` is reserved"),
        ({"exist_ok": True}, "`exist_ok` needs an `instance_id`"),
        ({"configuration": InstanceConfiguration(queuing=RunQueuing(priority=0))}, "between 1 and 9, not 0"),
        ({"configuration": InstanceConfiguration(queuing=RunQueuing(priority=10))}, "between 1 and 9, not 10"),
        (
            {"configuration": InstanceConfiguration(execution_class="small", integration_id="dbx")},
            "`execution_class` must be `integration` or unset",
        ),
        (
            {
                "configuration": InstanceConfiguration(
                    format=Format(format_input=FormatInput(input_type=ContentFormat.UNKNOWN))
                )
            },
            "must be `json` or `multi-file`",
        ),
    ],
)
def test_create_instance_rejects_invalid_arguments_before_any_request(
    server: MockServer, arguments: dict[str, Any], message: str
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).create_instance(workspace_id="routing", build_id="v1", **arguments)
    assert server.requests == []


def test_get_instance(server: MockServer) -> None:
    server.respond(Response.json(INSTANCE))
    instance = platform(server).get_instance(workspace_id="routing", instance_id="prod")

    assert calls(server) == ["GET /v1/applications/routing/instances/prod"]
    assert instance == Instance.from_dict(INSTANCE)
    assert instance.instance_id == "prod"
    assert instance.workspace_id == "routing"
    assert instance.build_id == "v1"
    assert instance.configuration == configuration()
    assert instance.locked is False
    assert instance.updated_at == datetime(2026, 10, 2, 8, 30, 0, 250000, tzinfo=UTC)


def test_get_instance_reads_an_unknown_input_format(server: MockServer) -> None:
    response = copy.deepcopy(INSTANCE)
    response["configuration"]["format"]["input"]["type"] = "csv-archive"
    response["working_directory"] = "src"
    server.respond(Response.json(response))
    instance = platform(server).get_instance(workspace_id="routing", instance_id="prod")

    assert instance.configuration.format is not None
    assert instance.configuration.format.format_input.input_type is ContentFormat.UNKNOWN


def test_get_instance_raises_the_status_of_a_missing_instance(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as raised:
        platform(server).get_instance(workspace_id="routing", instance_id="missing")
    assert raised.value.status == 404


def test_instance_exists(server: MockServer) -> None:
    server.respond(Response.json(INSTANCE), NOT_FOUND)
    root = platform(server)
    assert root.instance_exists(workspace_id="routing", instance_id="prod") is True
    assert root.instance_exists(workspace_id="routing", instance_id="missing") is False
    assert calls(server) == [
        "GET /v1/applications/routing/instances/prod",
        "GET /v1/applications/routing/instances/missing",
    ]


def test_list_instances(server: MockServer) -> None:
    latest = {**INSTANCE, "id": "latest", "name": "latest", "configuration": {}}
    server.respond(Response.json({"items": [INSTANCE, latest]}))
    instances = platform(server).list_instances(workspace_id="routing")

    assert calls(server) == ["GET /v1/applications/routing/instances"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert [instance.instance_id for instance in instances] == ["prod", "latest"]
    assert instances[0] == Instance.from_dict(INSTANCE)
    assert instances[1].configuration == InstanceConfiguration()


def test_update_instance_sends_every_parameter_and_unlocks_first(server: MockServer) -> None:
    current = {**INSTANCE, "locked": True, "unmodeled": {"kept": True}}
    updated = {**INSTANCE, "name": "Primary", "version_id": "v2"}
    server.respond(Response.json(INSTANCE), Response.json(current), Response.json(updated))
    instance = platform(server).update_instance(
        workspace_id="routing",
        instance_id="prod",
        name="Primary",
        description="",
        build_id="v2",
        configuration=InstanceConfiguration(execution_class="small", queuing=RunQueuing(priority=2)),
        locked=False,
    )

    assert calls(server) == [
        "PUT /v1/applications/routing/instances/prod/lock",
        "GET /v1/applications/routing/instances/prod",
        "PUT /v1/applications/routing/instances/prod",
    ]
    assert server.requests[0].json() == {"locked": False}
    assert server.requests[2].json() == {
        **current,
        "name": "Primary",
        "description": "",
        "version_id": "v2",
        "configuration": {
            **INSTANCE["configuration"],
            "execution_class": "small",
            "queuing": {"priority": 2, "disabled": False},
        },
    }
    assert instance == Instance.from_dict(updated)


def test_update_instance_locks_after_the_changes(server: MockServer) -> None:
    locked = {**INSTANCE, "locked": True}
    server.respond(Response.json(INSTANCE), Response.json(INSTANCE), Response.json(locked))
    instance = platform(server).update_instance(
        workspace_id="routing", instance_id="prod", description="Locked.", locked=True
    )

    assert calls(server) == [
        "GET /v1/applications/routing/instances/prod",
        "PUT /v1/applications/routing/instances/prod",
        "PUT /v1/applications/routing/instances/prod/lock",
    ]
    assert server.requests[1].json() == {**INSTANCE, "description": "Locked."}
    assert server.requests[2].json() == {"locked": True}
    assert instance.locked is True


def test_update_instance_only_locks_with_locked_alone(server: MockServer) -> None:
    server.respond(Response.json({**INSTANCE, "locked": True}))
    instance = platform(server).update_instance(workspace_id="routing", instance_id="prod", locked=True)

    assert calls(server) == ["PUT /v1/applications/routing/instances/prod/lock"]
    assert server.requests[0].json() == {"locked": True}
    assert instance.locked is True


def test_update_instance_refuses_a_locked_instance(server: MockServer) -> None:
    server.respond(Response.json({**INSTANCE, "locked": True}))
    with pytest.raises(InvalidError, match="the instance is locked"):
        platform(server).update_instance(workspace_id="routing", instance_id="prod", name="Primary")
    assert calls(server) == ["GET /v1/applications/routing/instances/prod"]


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        ({"instance_id": DEFAULT_INSTANCE_ID, "name": "Primary"}, "`default` is reserved"),
        ({"instance_id": "prod"}, "the update changes nothing"),
        ({"instance_id": "prod", "configuration": InstanceConfiguration()}, "the update changes nothing"),
        (
            {"instance_id": "prod", "configuration": InstanceConfiguration(queuing=RunQueuing(priority=10))},
            "between 1 and 9, not 10",
        ),
    ],
)
def test_update_instance_rejects_invalid_arguments_before_any_request(
    server: MockServer, arguments: dict[str, Any], message: str
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).update_instance(workspace_id="routing", **arguments)
    assert server.requests == []


def test_delete_instance(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_instance(workspace_id="routing", instance_id="prod") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/applications/routing/instances/prod"]


def test_the_sample_round_trips_through_the_model() -> None:
    instance = Instance.model_validate_json(json.dumps(INSTANCE))
    assert instance.to_dict() == INSTANCE
    assert json.loads(instance.to_json()) == INSTANCE


def test_instance_reads_attribute_and_wire_names() -> None:
    fields = {
        "name": "Production",
        "description": "",
        "configuration": {},
        "locked": False,
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
    }
    by_name = Instance.from_dict({"instance_id": "prod", "workspace_id": "routing", "build_id": "v1", **fields})
    by_alias = Instance.from_dict({"id": "prod", "application_id": "routing", "version_id": "v1", **fields})
    assert by_name == by_alias
    assert by_name.to_dict() == {"id": "prod", "application_id": "routing", "version_id": "v1", **fields}


def test_an_instance_is_frozen_and_its_configuration_is_not() -> None:
    instance = Instance.from_dict(INSTANCE)
    with pytest.raises(ValidationError):
        instance.name = "Other"
    configuration = InstanceConfiguration()
    configuration.options = {"solve.duration": "5s"}
    assert InstanceConfiguration().options is None
    assert configuration.to_dict() == {"options": {"solve.duration": "5s"}}
