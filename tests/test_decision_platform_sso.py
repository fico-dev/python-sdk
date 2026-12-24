import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import SsoConfiguration
from fico_sdk.errors import DecodeError, InvalidError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


SSO = sample("sso", "SsoConfiguration")
"""An SSO configuration with a metadata URL, as the Rust SDK emits it."""

METADATA_URL = "https://idp.example.com/saml/metadata"
METADATA_DOCUMENT = (
    '<md:EntityDescriptor xmlns:md="urn:oasis:names:tc:SAML:2.0:metadata" entityID="https://idp.example.com"/>'
)

CURRENT = {**SSO, "domain": "example.com"}
"""The configuration as the platform answers it, with a field that the SDK does not model."""

NOTHING = "nothing to update: set `metadata_url`, `metadata_document`, `enabled` or `allow_non_domain_users`"
BOTH = "set only one of `metadata_url` and `metadata_document`"


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_sso_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response(204))
    result = platform(server).create_sso(  # type: ignore[func-returns-value]
        allow_non_domain_users=True,
        enabled=True,
        metadata_url=METADATA_URL,
        metadata_document="",
    )

    assert result is None
    assert calls(server) == ["POST /v1/enterprise/sso"]
    assert server.requests[0].json() == {
        "allow_non_domain_users": True,
        "enabled": True,
        "metadata_url": METADATA_URL,
    }


def test_create_sso_from_a_document_with_the_defaults(server: MockServer) -> None:
    server.respond(Response(204))
    platform(server).create_sso(metadata_document=METADATA_DOCUMENT)

    assert server.requests[0].json() == {
        "allow_non_domain_users": False,
        "enabled": False,
        "metadata_document": METADATA_DOCUMENT,
    }


@pytest.mark.parametrize(
    ("metadata_url", "metadata_document", "message"),
    [
        (None, None, "set `metadata_url` or `metadata_document`"),
        ("", "", "set `metadata_url` or `metadata_document`"),
        (METADATA_URL, METADATA_DOCUMENT, BOTH),
    ],
)
def test_create_sso_needs_exactly_one_metadata_source(
    server: MockServer,
    metadata_url: str | None,
    metadata_document: str | None,
    message: str,
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).create_sso(metadata_url=metadata_url, metadata_document=metadata_document)
    assert server.requests == []


def test_get_sso(server: MockServer) -> None:
    server.respond(Response.json(CURRENT))
    sso = platform(server).get_sso()

    assert calls(server) == ["GET /v1/enterprise/sso"]
    assert sso.allow_non_domain_users is True
    assert sso.enabled is True
    assert sso.metadata_url == METADATA_URL
    assert sso.metadata_document is None
    assert sso.mapped_domains == ["example.org", "example.net"]
    assert sso == SsoConfiguration.from_dict(SSO)


def test_get_sso_reads_a_minimal_configuration(server: MockServer) -> None:
    server.respond(Response.json({"metadata_document": METADATA_DOCUMENT}))
    sso = platform(server).get_sso()

    assert sso.allow_non_domain_users is False
    assert sso.enabled is None
    assert sso.metadata_document == METADATA_DOCUMENT
    assert sso.mapped_domains is None


def test_enable_and_disable_sso(server: MockServer) -> None:
    server.respond(Response(204), Response(204))
    root = platform(server)
    assert root.enable_sso() is None  # type: ignore[func-returns-value]
    assert root.disable_sso() is None  # type: ignore[func-returns-value]
    assert calls(server) == ["PUT /v1/enterprise/sso/enable", "PUT /v1/enterprise/sso/disable"]


def test_update_sso_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(CURRENT), Response(204))
    result = platform(server).update_sso(  # type: ignore[func-returns-value]
        metadata_url="",
        metadata_document=METADATA_DOCUMENT,
        enabled=False,
        allow_non_domain_users=False,
    )

    assert result is None
    assert calls(server) == ["GET /v1/enterprise/sso", "PUT /v1/enterprise/sso"]
    # The new source replaces the old one, and the fields the SDK does not model go back as they came.
    expected = {key: value for key, value in CURRENT.items() if key != "metadata_url"}
    assert server.requests[1].json() == {
        **expected,
        "metadata_document": METADATA_DOCUMENT,
        "enabled": False,
        "allow_non_domain_users": False,
    }


def test_update_sso_changes_the_metadata_url_and_keeps_the_rest(server: MockServer) -> None:
    server.respond(Response.json(CURRENT), Response(204))
    platform(server).update_sso(metadata_url=f"{METADATA_URL}/v2")
    assert server.requests[1].json() == {**CURRENT, "metadata_url": f"{METADATA_URL}/v2"}


def test_update_sso_keeps_the_source_when_it_changes_other_fields(server: MockServer) -> None:
    server.respond(Response.json(CURRENT), Response(204))
    platform(server).update_sso(enabled=False, allow_non_domain_users=True)
    assert server.requests[1].json() == {**CURRENT, "enabled": False, "allow_non_domain_users": True}


@pytest.mark.parametrize(
    ("metadata_url", "metadata_document", "enabled", "message"),
    [
        (None, None, None, NOTHING),
        ("", "", None, NOTHING),
        (METADATA_URL, METADATA_DOCUMENT, None, BOTH),
        (METADATA_URL, METADATA_DOCUMENT, False, BOTH),
    ],
)
def test_update_sso_needs_a_change_and_at_most_one_metadata_source(
    server: MockServer,
    metadata_url: str | None,
    metadata_document: str | None,
    enabled: bool | None,
    message: str,
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).update_sso(metadata_url=metadata_url, metadata_document=metadata_document, enabled=enabled)
    assert server.requests == []


def test_update_sso_raises_for_a_configuration_that_is_not_an_object(server: MockServer) -> None:
    server.respond(Response.json([METADATA_URL]))
    with pytest.raises(DecodeError):
        platform(server).update_sso(metadata_url=METADATA_URL)
    assert calls(server) == ["GET /v1/enterprise/sso"]


def test_delete_sso(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_sso() is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/enterprise/sso"]


def test_delete_sso_domain(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_sso_domain(domain="example.org") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/enterprise/sso/domains/example.org"]


def test_domains_are_encoded_in_paths(server: MockServer) -> None:
    server.respond(Response(204))
    root = platform(server)
    root.delete_sso_domain(domain="a#b c?d")
    assert calls(server) == ["DELETE /v1/enterprise/sso/domains/a%23b%20c%3Fd"]
    for domain in ["", ".", "..", "a/b"]:
        with pytest.raises(InvalidError):
            root.delete_sso_domain(domain=domain)
    assert len(server.requests) == 1


def test_the_sample_round_trips_through_the_model() -> None:
    sso = SsoConfiguration.model_validate_json(json.dumps(SSO))
    assert sso.to_dict() == SSO
    assert json.loads(sso.to_json()) == SSO


def test_an_sso_configuration_is_frozen() -> None:
    sso = SsoConfiguration.from_dict(SSO)
    with pytest.raises(ValidationError):
        sso.enabled = False
