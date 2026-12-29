import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    ExecutableType,
    Integration,
    IntegrationHealth,
    IntegrationHealthStatus,
    IntegrationProvider,
    IntegrationType,
)
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


INTEGRATION = sample("integration", "Integration")
"""An integration as a get returns it, with its `provider_config`, as the Rust SDK emits it."""

CONFIG = INTEGRATION["provider_config"]
"""The provider's configuration of `INTEGRATION`, with its credentials."""

SUMMARY = {key: value for key, value in INTEGRATION.items() if key != "provider_config"}
"""`INTEGRATION` as a list has it: without its `provider_config`."""

HEALTH = sample("integration", "IntegrationHealth")
"""A health report, with a message."""

NOT_FOUND = Response(404, b"integration not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def create(**kwargs: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return the arguments of a valid `create_integration`, with `kwargs` over them."""
    return {
        "integration_type": IntegrationType.COMPUTE,
        "executable_types": [ExecutableType.PYTHON],
        "provider": IntegrationProvider.DBX,
        "provider_config": CONFIG,
        "integration_id": "dbx-1",
        "name": "Databricks",
        "description": "Runs on Databricks.",
        "workspace_ids": ["routing"],
        **kwargs,
    }


def test_create_integration_sends_every_parameter(server: MockServer) -> None:
    server.respond(NOT_FOUND, Response.json(INTEGRATION, status=201))
    integration = platform(server).create_integration(
        integration_type=IntegrationType.COMPUTE,
        executable_types=[ExecutableType.PYTHON, ExecutableType.JAVA],
        provider=IntegrationProvider.DBX,
        provider_config=CONFIG,
        integration_id="dbx-1",
        name="Databricks",
        description="Runs on Databricks.",
        is_global=False,
        workspace_ids=("routing", "scheduling"),
        exist_ok=True,
    )

    assert calls(server) == ["GET /v1/integrations/dbx-1", "POST /v1/integrations"]
    assert server.requests[1].json() == {
        "id": "dbx-1",
        "name": "Databricks",
        "description": "Runs on Databricks.",
        "global": False,
        "application_ids": ["routing", "scheduling"],
        "type": "compute",
        "exec_types": ["python", "java"],
        "provider": "dbx",
        "provider_config": CONFIG,
    }
    assert integration == Integration.from_dict(INTEGRATION)
    assert integration.provider_config == CONFIG


def test_create_integration_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION, status=201))
    platform(server).create_integration(
        integration_type=IntegrationType.DATA,
        executable_types=[ExecutableType.PYTHON],
        provider=IntegrationProvider.AWS_BATCH,
        provider_config={},
        is_global=True,
    )

    assert calls(server) == ["POST /v1/integrations"]
    body = server.requests[0].json()
    assert body["id"].startswith("integration-")
    assert body == {
        "id": body["id"],
        "name": body["id"],
        "description": "",
        "global": True,
        "application_ids": [],
        "type": "data",
        "exec_types": ["python"],
        "provider": "aws-batch",
        "provider_config": {},
    }


def test_create_integration_names_it_after_its_id_when_the_name_is_empty(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION, status=201))
    platform(server).create_integration(**create(name=""))
    body = server.requests[0].json()
    assert body["name"] == "dbx-1"


def test_create_integration_takes_plain_strings(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION, status=201))
    kwargs: dict[str, Any] = {"integration_type": "compute", "executable_types": ["go"], "provider": "aws-batch"}
    platform(server).create_integration(**create(**kwargs))
    body = server.requests[0].json()
    assert (body["type"], body["exec_types"], body["provider"]) == ("compute", ["go"], "aws-batch")


def test_create_integration_returns_the_existing_one_with_exist_ok(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION))
    integration = platform(server).create_integration(**create(exist_ok=True))
    assert calls(server) == ["GET /v1/integrations/dbx-1"]
    assert integration.integration_id == "dbx-1"


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"integration_id": None, "exist_ok": True}, "`exist_ok` needs an `integration_id`"),
        ({"is_global": True}, "a global integration has no `workspace_ids`: every workspace may use it"),
        ({"workspace_ids": []}, "an integration that is not global needs `workspace_ids`"),
        ({"executable_types": []}, "`executable_types` needs at least one type"),
    ],
)
def test_create_integration_rejects_what_the_platform_would_refuse(
    server: MockServer, kwargs: dict[str, Any], message: str
) -> None:
    with pytest.raises(InvalidError) as caught:
        platform(server).create_integration(**create(**kwargs))
    assert str(caught.value) == f"invalid argument: {message}"
    assert server.requests == []


@pytest.mark.parametrize(
    ("kwargs", "argument"),
    [
        ({"integration_type": IntegrationType.UNKNOWN}, "integration_type"),
        ({"provider": IntegrationProvider.UNKNOWN}, "provider"),
        ({"executable_types": [ExecutableType.PYTHON, ExecutableType.UNKNOWN]}, "executable_types"),
    ],
)
def test_create_integration_rejects_unknown_values(server: MockServer, kwargs: dict[str, Any], argument: str) -> None:
    with pytest.raises(ValueError, match=argument) as caught:
        platform(server).create_integration(**create(**kwargs))
    assert not isinstance(caught.value, InvalidError)
    assert server.requests == []


def test_get_integration(server: MockServer) -> None:
    server.respond(Response.json({**INTEGRATION, "owner": "dev@example.com"}))
    integration = platform(server).get_integration(integration_id="dbx-1")

    assert calls(server) == ["GET /v1/integrations/dbx-1"]
    assert integration.integration_id == "dbx-1"
    assert integration.name == "Databricks"
    assert integration.description == "Runs on Databricks."
    assert integration.is_global is False
    assert integration.workspace_ids == ["routing"]
    assert integration.integration_type is IntegrationType.COMPUTE
    assert integration.executable_types == [ExecutableType.PYTHON]
    assert integration.provider is IntegrationProvider.DBX
    assert integration.provider_config == CONFIG
    assert integration.created_at == datetime(2026, 10, 30, 10, tzinfo=UTC)
    assert integration.updated_at == datetime(2026, 10, 31, 8, 30, tzinfo=UTC)
    # A field that the SDK doesn't model is dropped, as the Rust SDK drops it.
    assert integration.to_dict() == INTEGRATION


def test_get_integration_reads_unknown_values_as_unknown(server: MockServer) -> None:
    server.respond(
        Response.json({**INTEGRATION, "type": "storage", "provider": "acme", "exec_types": ["python", "rust"]})
    )
    integration = platform(server).get_integration(integration_id="dbx-1")
    assert integration.integration_type is IntegrationType.UNKNOWN
    assert integration.provider is IntegrationProvider.UNKNOWN
    assert integration.executable_types == [ExecutableType.PYTHON, ExecutableType.UNKNOWN]


def test_get_integration_raises_the_status_of_a_missing_integration(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_integration(integration_id="missing")
    assert caught.value.status == 404


def test_integration_exists(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION), NOT_FOUND, Response(500, b"boom"))
    root = platform(server)
    assert root.integration_exists(integration_id="dbx-1") is True
    assert root.integration_exists(integration_id="dbx-2") is False
    with pytest.raises(StatusError) as caught:
        root.integration_exists(integration_id="dbx-1")
    assert caught.value.status == 500
    assert calls(server) == ["GET /v1/integrations/dbx-1", "GET /v1/integrations/dbx-2", "GET /v1/integrations/dbx-1"]


def test_list_integrations_reads_every_page(server: MockServer) -> None:
    second = {**SUMMARY, "id": "dbx-2"}
    server.respond(
        Response.json({"items": [SUMMARY], "next_page_token": "page-2"}),
        Response.json({"items": [second]}),
    )
    integrations = platform(server).list_integrations()

    assert calls(server) == ["GET /v1/integrations", "GET /v1/integrations"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert [integration.integration_id for integration in integrations] == ["dbx-1", "dbx-2"]
    assert integrations[0] == Integration.from_dict(SUMMARY)
    assert integrations[0].provider_config is None


def test_update_integration_sends_every_parameter(server: MockServer) -> None:
    config = {"job_id": 456, "client_id": "example-client", "workspace_url": "https://dbc.example.com"}
    updated = {
        **INTEGRATION,
        "name": "Databricks prod",
        "description": "",
        "global": False,
        "application_ids": ["routing", "scheduling"],
        "exec_types": ["python", "binary"],
        "provider_config": config,
    }
    server.respond(Response.json({**INTEGRATION, "owner": "dev@example.com"}), Response.json(updated))
    integration = platform(server).update_integration(
        integration_id="dbx-1",
        name="Databricks prod",
        description="",
        is_global=False,
        workspace_ids=("routing", "scheduling"),
        executable_types=[ExecutableType.PYTHON, ExecutableType.BINARY],
        provider_config=config,
    )

    assert calls(server) == ["GET /v1/integrations/dbx-1", "PUT /v1/integrations/dbx-1"]
    # The whole integration goes back, with the fields that the SDK doesn't model.
    assert server.requests[1].json() == {**updated, "owner": "dev@example.com"}
    assert integration == Integration.from_dict(updated)


def test_update_integration_keeps_the_fields_left_unset(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION), Response.json({**INTEGRATION, "name": "Databricks prod"}))
    integration = platform(server).update_integration(integration_id="dbx-1", name="Databricks prod")
    assert server.requests[1].json() == {**INTEGRATION, "name": "Databricks prod"}
    assert integration.name == "Databricks prod"


def test_update_integration_checks_the_merged_integration(server: MockServer) -> None:
    server.respond(Response.json(INTEGRATION))
    with pytest.raises(InvalidError, match="a global integration has no `workspace_ids`"):
        platform(server).update_integration(integration_id="dbx-1", is_global=True)
    assert calls(server) == ["GET /v1/integrations/dbx-1"]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "nothing to update"),
        ({"executable_types": []}, "`executable_types` needs at least one type"),
    ],
)
def test_update_integration_rejects_an_empty_update(server: MockServer, kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).update_integration(integration_id="dbx-1", **kwargs)
    assert server.requests == []


def test_update_integration_rejects_unknown_executable_types(server: MockServer) -> None:
    with pytest.raises(ValueError, match="executable_types") as caught:
        platform(server).update_integration(integration_id="dbx-1", executable_types=[ExecutableType.UNKNOWN])
    assert not isinstance(caught.value, InvalidError)
    assert server.requests == []


def test_delete_integration(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_integration(integration_id="dbx-1") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/integrations/dbx-1"]


@pytest.mark.parametrize("integration_id", ["", "..", "a/b"])
def test_integration_ids_that_change_the_path_are_invalid(server: MockServer, integration_id: str) -> None:
    with pytest.raises(InvalidError):
        platform(server).delete_integration(integration_id=integration_id)
    assert server.requests == []


def test_get_integration_health(server: MockServer) -> None:
    server.respond(Response.json(HEALTH))
    health = platform(server).get_integration_health(integration_id="dbx-1")

    assert calls(server) == ["GET /v1/integrations/dbx-1/health"]
    assert health.status is IntegrationHealthStatus.HEALTHY
    assert health.message == "The job ran."
    assert health.last_updated == datetime(2026, 10, 30, 10, tzinfo=UTC)
    assert health == IntegrationHealth.from_dict(HEALTH)


def test_get_integration_health_reads_unknown_statuses_and_no_message(server: MockServer) -> None:
    server.respond(Response.json({"status": "degraded", "last_updated": "2026-10-30T10:00:00Z"}))
    health = platform(server).get_integration_health(integration_id="dbx-1")
    assert health.status is IntegrationHealthStatus.UNKNOWN
    assert health.message is None


def test_without_provider_config_drops_the_credentials() -> None:
    integration = Integration.from_dict(INTEGRATION)
    without = integration.without_provider_config()
    assert without.provider_config is None
    assert without.to_dict() == SUMMARY
    assert integration.provider_config == CONFIG


def test_repr_never_shows_the_provider_config() -> None:
    integration = Integration.from_dict(INTEGRATION)
    assert "example-client-secret" not in repr(integration)
    assert "example-client-secret" not in str(integration)
    assert "example-client-secret" in integration.to_json()


def test_validation_errors_never_show_the_provider_config() -> None:
    with pytest.raises(ValidationError) as caught:
        Integration.from_dict({"provider_config": {"client_secret": "example-client-secret"}})
    assert "example-client-secret" not in str(caught.value)


def test_the_samples_round_trip_through_the_models() -> None:
    assert Integration.from_dict(INTEGRATION).to_dict() == INTEGRATION
    assert IntegrationHealth.from_dict(HEALTH).to_dict() == HEALTH


def test_integration_reads_attribute_and_wire_names() -> None:
    by_name = Integration(
        integration_id="dbx-1",
        name="Databricks",
        is_global=True,
        integration_type=IntegrationType.COMPUTE,
        executable_types=[ExecutableType.PYTHON],
        provider=IntegrationProvider.DBX,
        created_at=datetime(2026, 10, 30, 10, tzinfo=UTC),
        updated_at=datetime(2026, 10, 30, 10, tzinfo=UTC),
    )
    by_alias = Integration.from_dict(
        {
            "id": "dbx-1",
            "name": "Databricks",
            "global": True,
            "type": "compute",
            "exec_types": ["python"],
            "provider": "dbx",
            "created_at": "2026-10-30T10:00:00Z",
            "updated_at": "2026-10-30T10:00:00Z",
        }
    )
    assert by_name == by_alias
    assert by_name.to_dict() == {
        "id": "dbx-1",
        "name": "Databricks",
        "global": True,
        "type": "compute",
        "exec_types": ["python"],
        "provider": "dbx",
        "created_at": "2026-10-30T10:00:00Z",
        "updated_at": "2026-10-30T10:00:00Z",
    }


def test_integration_models_are_frozen() -> None:
    with pytest.raises(ValidationError):
        Integration.from_dict(INTEGRATION).name = "Other"
    with pytest.raises(ValidationError):
        IntegrationHealth.from_dict(HEALTH).message = "Other"
