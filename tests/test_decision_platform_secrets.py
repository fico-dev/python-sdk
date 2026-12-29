"""The secrets collection methods of `Platform` against the mock server, and the secrets models.

Each method's parameters reach the Rust SDK and its result comes back as its model, and no secret value shows in a
`repr()`, a `str()` or an exception message, while the requests send the real values.
"""

import copy
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from fico_sdk.decision import Secret, SecretsCollection, SecretsCollectionSummary, SecretType
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str, index: int = 0) -> dict[str, Any]:
    """Return a drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][index]
    return value


SUMMARY = sample("secrets", "SecretsCollectionSummary")
"""A secrets collection without its secrets, as the Rust SDK emits it."""

COLLECTION = sample("secrets", "SecretsCollection")
"""A secrets collection with its secrets and their values, as the Rust SDK emits it."""

VALUES = ("key-123", "license-456")
"""The values of `COLLECTION`'s secrets, which no `repr()`, `str()` or error may show."""

MASKED = "***************"
"""A value as the platform masks it."""

NOT_FOUND = Response(404, b"secrets collection not found")


def secrets() -> list[Secret]:
    """Return the secrets of `COLLECTION`, with their values."""
    return [
        Secret(secret_type=SecretType.ENV, location="MAP_API_KEY", value=SecretStr("key-123")),
        Secret(secret_type=SecretType.FILE, location="licenses/solver.lic", value=SecretStr("license-456")),
    ]


def masked() -> dict[str, Any]:
    """Return `COLLECTION` as the platform returns it, with masked values."""
    collection = copy.deepcopy(COLLECTION)
    for secret in collection["secrets"]:
        secret["value"] = MASKED
    return collection


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def assert_hidden(text: str) -> None:
    """Check that `text` shows no secret value."""
    for value in VALUES:
        assert value not in text, text


def test_create_secrets_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(SUMMARY))
    summary = platform(server).create_secrets(
        workspace_id="routing",
        secrets=secrets(),
        collection_id="keys",
        name="Keys",
        description="Keys of the map service.",
    )

    assert calls(server) == ["POST /v1/applications/routing/secrets"]
    assert server.requests[0].json() == {
        "id": "keys",
        "name": "Keys",
        "description": "Keys of the map service.",
        "secrets": COLLECTION["secrets"],
    }
    assert summary.collection_id == "keys"
    assert summary.workspace_id == "routing"
    assert summary.name == "Keys"
    assert summary.description == "Keys of the map service."
    assert summary.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert summary.updated_at == datetime(2026, 10, 2, 8, 30, tzinfo=UTC)
    assert summary == SecretsCollectionSummary.from_dict(SUMMARY)


def test_create_secrets_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(SUMMARY))
    platform(server).create_secrets(workspace_id="routing", secrets=secrets())

    body = server.requests[0].json()
    assert re.fullmatch(r"secrets-[a-z0-9]{8}", body["id"]), body["id"]
    assert body == {"id": body["id"], "name": body["id"], "secrets": COLLECTION["secrets"]}


def test_create_secrets_names_a_collection_after_its_id(server: MockServer) -> None:
    server.respond(Response.json(SUMMARY))
    platform(server).create_secrets(workspace_id="routing", secrets=secrets(), collection_id="keys", name="")
    assert server.requests[0].json() == {"id": "keys", "name": "keys", "secrets": COLLECTION["secrets"]}


def test_create_secrets_needs_at_least_one_secret(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="`secrets` needs at least one secret"):
        platform(server).create_secrets(workspace_id="routing", secrets=[])
    assert server.requests == []


def test_create_secrets_rejects_an_unknown_type(server: MockServer) -> None:
    unknown = secrets()
    unknown[0].secret_type = SecretType.UNKNOWN
    with pytest.raises(InvalidError, match=r"`secrets\[0\].type` must be `env` or `file`"):
        platform(server).create_secrets(workspace_id="routing", secrets=unknown)
    assert server.requests == []


def test_create_and_update_need_a_value_for_every_secret(server: MockServer) -> None:
    stripped = secrets()
    stripped[1].value = None
    root = platform(server)
    with pytest.raises(InvalidError, match=r"`secrets\[1\]` has no `value`"):
        root.create_secrets(workspace_id="routing", secrets=stripped)
    with pytest.raises(InvalidError, match=r"`secrets\[1\]` has no `value`"):
        root.update_secrets(workspace_id="routing", collection_id="keys", secrets=stripped)
    assert server.requests == []


def test_get_secrets(server: MockServer) -> None:
    server.respond(Response.json(COLLECTION))
    collection = platform(server).get_secrets(workspace_id="routing", collection_id="keys")

    assert calls(server) == ["GET /v1/applications/routing/secrets/keys"]
    assert collection.collection_id == "keys"
    assert collection.workspace_id == "routing"
    assert collection.name == "Keys"
    assert collection.description == "Keys of the map service."
    assert collection.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert collection.secrets == secrets()
    key, license_ = collection.secrets
    assert key.secret_type is SecretType.ENV
    assert key.location == "MAP_API_KEY"
    assert key.value is not None and key.value.get_secret_value() == "key-123"
    assert license_.secret_type is SecretType.FILE
    assert collection == SecretsCollection.from_dict(COLLECTION)
    assert collection.to_dict() == COLLECTION


def test_get_secrets_reads_masked_values_and_unknown_types(server: MockServer) -> None:
    fetched = masked()
    fetched["secrets"][0]["type"] = "vault"
    del fetched["secrets"][1]["value"]
    server.respond(Response.json(fetched))
    collection = platform(server).get_secrets(workspace_id="routing", collection_id="keys")

    vault, license_ = collection.secrets
    assert vault.secret_type is SecretType.UNKNOWN
    assert vault.value is not None and vault.value.get_secret_value() == MASKED
    assert license_.secret_type is SecretType.FILE
    assert license_.value is None


def test_get_secrets_raises_the_status_of_a_missing_collection(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_secrets(workspace_id="routing", collection_id="missing")
    assert caught.value.status == 404


def test_list_secrets_reads_every_page(server: MockServer) -> None:
    second = sample("secrets", "SecretsCollectionSummary", 1)
    server.respond(
        Response.json({"items": [SUMMARY], "next_page_token": "page-2"}),
        Response.json({"items": [second]}),
    )
    collections = platform(server).list_secrets(workspace_id="routing")

    assert calls(server) == ["GET /v1/applications/routing/secrets"] * 2
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert collections == [SecretsCollectionSummary.from_dict(SUMMARY), SecretsCollectionSummary.from_dict(second)]
    assert collections[1].created_at == datetime(2026, 10, 1, 12, 0, 0, 123456, tzinfo=UTC)


def test_update_secrets_sends_only_the_fields_that_are_set(server: MockServer) -> None:
    updated = {**SUMMARY, "description": "Keys of the map and traffic services."}
    server.respond(Response.json(updated))
    summary = platform(server).update_secrets(
        workspace_id="routing",
        collection_id="keys",
        description="Keys of the map and traffic services.",
    )

    # One request, without the secrets: the platform masks their values, and rejects masked values sent back.
    assert calls(server) == ["PATCH /v1/applications/routing/secrets/keys"]
    assert server.requests[0].json() == {"description": "Keys of the map and traffic services."}
    assert summary.description == "Keys of the map and traffic services."
    assert summary == SecretsCollectionSummary.from_dict(updated)


def test_update_secrets_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(masked()), Response.json(SUMMARY))
    summary = platform(server).update_secrets(
        workspace_id="routing",
        collection_id="keys",
        name="Tokens",
        description="Tokens of the traffic service.",
        secrets=[
            Secret(secret_type=SecretType.ENV, location="MAP_API_KEY", value=SecretStr("key-789")),
            Secret(secret_type=SecretType.ENV, location="TRAFFIC_TOKEN", value=SecretStr("token-789")),
        ],
        keep_existing=False,
    )

    assert calls(server) == [
        "GET /v1/applications/routing/secrets/keys",
        "PATCH /v1/applications/routing/secrets/keys",
    ]
    # An existing secret is updated, a new one created, and the rest deleted, by type and location: no masked value
    # goes back.
    assert server.requests[1].json() == {
        "name": "Tokens",
        "description": "Tokens of the traffic service.",
        "operations": [
            {"op": "update", "type": "env", "location": "MAP_API_KEY", "value": "key-789"},
            {"op": "create", "type": "env", "location": "TRAFFIC_TOKEN", "value": "token-789"},
            {"op": "delete", "type": "file", "location": "licenses/solver.lic"},
        ],
    }
    assert summary == SecretsCollectionSummary.from_dict(SUMMARY)


def test_update_secrets_keeps_the_secrets_left_out_with_keep_existing(server: MockServer) -> None:
    server.respond(Response.json(masked()), Response.json(SUMMARY))
    platform(server).update_secrets(
        workspace_id="routing",
        collection_id="keys",
        secrets=[Secret(secret_type=SecretType.ENV, location="TRAFFIC_TOKEN", value=SecretStr("token-789"))],
        keep_existing=True,
    )
    assert server.requests[1].json() == {
        "operations": [{"op": "create", "type": "env", "location": "TRAFFIC_TOKEN", "value": "token-789"}],
    }


def test_update_secrets_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="set at least one of `name`, `description` and `secrets`"):
        platform(server).update_secrets(workspace_id="routing", collection_id="keys", keep_existing=True)
    assert server.requests == []


def test_update_secrets_needs_at_least_one_secret(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="`secrets` needs at least one secret"):
        platform(server).update_secrets(workspace_id="routing", collection_id="keys", secrets=[])
    assert server.requests == []


def test_update_secrets_rejects_the_same_secret_twice(server: MockServer) -> None:
    twice = [secrets()[0], secrets()[0]]
    with pytest.raises(InvalidError, match="`secrets` has the env secret `MAP_API_KEY` more than once"):
        platform(server).update_secrets(workspace_id="routing", collection_id="keys", secrets=twice)
    assert server.requests == []


def test_delete_secrets(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_secrets(workspace_id="routing", collection_id="keys") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/applications/routing/secrets/keys"]


def test_without_values_removes_every_value() -> None:
    collection = SecretsCollection.from_dict(masked())
    stripped = collection.without_values()

    assert all(secret.value is None for secret in stripped.secrets)
    expected = {
        **SUMMARY,
        "secrets": [
            {"type": "env", "location": "MAP_API_KEY"},
            {"type": "file", "location": "licenses/solver.lic"},
        ],
    }
    assert stripped.to_dict() == expected
    assert SecretsCollection.from_dict(expected) == stripped
    # A copy: the collection keeps its values.
    assert collection.to_dict() == masked()


def test_the_samples_round_trip_through_the_models() -> None:
    for type_, index in ((SecretsCollectionSummary, 0), (SecretsCollection, 0), (Secret, 0), (Secret, 1)):
        value = sample("secrets", type_.__name__, index)
        model = type_.model_validate_json(json.dumps(value))
        assert model.to_dict() == value
        assert json.loads(model.to_json()) == value


def test_secret_reads_attribute_and_wire_names() -> None:
    by_name = Secret.from_dict({"secret_type": "file", "location": "license.lic", "value": "license-456"})
    assert by_name == Secret.from_dict({"type": "file", "location": "license.lic", "value": "license-456"})
    assert by_name.to_dict() == {"type": "file", "location": "license.lic", "value": "license-456"}
    assert SecretsCollectionSummary.from_dict(
        {**SUMMARY, "collection_id": "keys", "workspace_id": "routing"}
    ) == SecretsCollectionSummary.from_dict(SUMMARY)


def test_a_collection_is_frozen_and_a_secret_is_mutable() -> None:
    collection = SecretsCollection.from_dict(COLLECTION)
    with pytest.raises(ValidationError):
        collection.name = "Other"
    secret = secrets()[0]
    secret.location = "TRAFFIC_TOKEN"
    assert secret.location == "TRAFFIC_TOKEN"


def test_assigning_a_string_to_a_secret_value_keeps_it_hidden() -> None:
    secret = secrets()[0]
    secret.value = "key-999"  # type: ignore[assignment]
    assert "key-999" not in repr(secret)
    assert secret.to_dict()["value"] == "key-999"
    with pytest.raises(ValidationError) as caught:
        secret.value = 5  # type: ignore[assignment]
    assert "input_value" not in str(caught.value)


def test_requests_and_to_dict_carry_the_real_values() -> None:
    secret = secrets()[0]
    assert secret.to_dict() == {"type": "env", "location": "MAP_API_KEY", "value": "key-123"}
    assert json.loads(secret.to_json())["value"] == "key-123"
    assert secret.value is not None and secret.value.get_secret_value() == "key-123"


def test_no_secret_value_shows_in_repr_or_str(server: MockServer) -> None:
    server.respond(Response.json(COLLECTION))
    collection = platform(server).get_secrets(workspace_id="routing", collection_id="keys")
    for value in (*secrets(), collection, SecretsCollection.from_dict(COLLECTION)):
        assert_hidden(repr(value))
        assert_hidden(str(value))
        assert "MAP_API_KEY" in repr(value) or "licenses/solver.lic" in repr(value)
    assert_hidden(repr(secrets()))


@pytest.mark.parametrize(
    ("model", "data"),
    [
        (Secret, {"value": "key-123"}),
        (Secret, {"location": "MAP_API_KEY", "value": "key-123"}),
        (SecretsCollection, {**COLLECTION, "secrets": [{"location": "MAP_API_KEY", "value": "key-123"}]}),
        (SecretsCollection, {key: value for key, value in COLLECTION.items() if key != "name"}),
    ],
)
def test_no_secret_value_shows_in_validation_errors(model: type[Secret | SecretsCollection], data: Any) -> None:  # noqa: ANN401
    with pytest.raises(ValidationError) as caught:
        model.model_validate(data)
    assert_hidden(str(caught.value))
    assert_hidden(repr(caught.value))
    with pytest.raises(ValidationError) as caught:
        model.model_validate_json(json.dumps(data))
    assert_hidden(str(caught.value))


def test_no_secret_value_shows_in_the_errors_of_a_call(server: MockServer) -> None:
    root = platform(server)
    stripped = secrets()
    stripped[1].value = None
    twice = [secrets()[0], secrets()[0]]
    with pytest.raises(InvalidError) as created:
        root.create_secrets(workspace_id="routing", secrets=stripped)
    with pytest.raises(InvalidError) as updated:
        root.update_secrets(workspace_id="routing", collection_id="keys", secrets=twice)
    for caught in (created, updated):
        assert_hidden(str(caught.value))
        assert_hidden(repr(caught.value))
    assert server.requests == []
