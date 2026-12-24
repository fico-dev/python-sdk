import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import Account, AccountMember, AccountMemberRole
from fico_sdk.errors import DecodeError, InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


ACCOUNT = sample("account", "Account")
"""An account, as the Rust SDK emits it."""

UNMODELED = {"parent": {"id": "acct-1", "admin": True}}
"""A field of the platform's account that the SDK does not model."""


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_account_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(ACCOUNT, status=201))
    account = platform(server).create_account(
        name="Delivery Planning",
        admins=["ada@example.com", "grace@example.com"],
    )

    assert calls(server) == ["POST /v1/organization"]
    assert server.requests[0].json() == {
        "name": "Delivery Planning",
        "admins": ["ada@example.com", "grace@example.com"],
    }
    assert account == Account.from_dict(ACCOUNT)


@pytest.mark.parametrize(
    ("admins", "message"),
    [
        ([], "`admins` needs at least one email"),
        (["ada@example.com", ""], "`admins` has a blank email"),
        ([" "], "`admins` has a blank email"),
    ],
)
def test_create_account_needs_admins(server: MockServer, admins: list[str], message: str) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).create_account(name="Delivery Planning", admins=admins)
    assert server.requests == []


def test_get_account(server: MockServer) -> None:
    server.respond(Response.json({**ACCOUNT, **UNMODELED}))
    account = platform(server).get_account(account_id="acct-7")

    assert calls(server) == ["GET /v1/organization/acct-7"]
    assert account.account_id == "acct-7"
    assert account.name == "Delivery Planning"
    assert account.members is not None
    root, admin, viewer = account.members
    assert root == AccountMember(email="ada@example.com", role=AccountMemberRole.ROOT, pending_invite=False)
    assert admin.email == "grace@example.com"
    assert admin.role is AccountMemberRole.ADMIN
    assert admin.pending_invite is True
    assert viewer.role is AccountMemberRole.VIEWER
    assert viewer.pending_invite is None
    assert account.to_dict() == ACCOUNT


def test_get_account_reads_a_minimal_account_and_unknown_roles(server: MockServer) -> None:
    server.respond(Response.json({"id": "acct-7", "members": [{"email": "new@example.com", "role": "unassigned"}]}))
    account = platform(server).get_account(account_id="acct-7")

    assert account.name is None
    assert account.members == [AccountMember(email="new@example.com", role=AccountMemberRole.UNKNOWN)]


def test_get_account_raises_the_status_of_a_missing_account(server: MockServer) -> None:
    server.respond(Response(404, b"organization not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).get_account(account_id="missing")
    assert caught.value.status == 404


def test_update_account_sends_the_whole_account_back(server: MockServer) -> None:
    current = {**ACCOUNT, **UNMODELED}
    server.respond(Response.json(current), Response.json({"name": "Route Planning"}))
    account = platform(server).update_account(account_id="acct-7", name="Route Planning")

    assert calls(server) == ["GET /v1/organization/acct-7", "PUT /v1/organization/acct-7"]
    assert server.requests[1].json() == {**current, "name": "Route Planning"}
    assert account == Account.from_dict({**ACCOUNT, "name": "Route Planning"})


def test_update_account_takes_the_platforms_values(server: MockServer) -> None:
    server.respond(Response.json(ACCOUNT), Response.json({"name": "Route Planning (2)"}))
    account = platform(server).update_account(account_id="acct-7", name="Route Planning")
    assert account.name == "Route Planning (2)"


@pytest.mark.parametrize("name", [None, ""])
def test_update_account_needs_a_name(server: MockServer, name: str | None) -> None:
    with pytest.raises(InvalidError, match="nothing to update: set `name`"):
        platform(server).update_account(account_id="acct-7", name=name)
    assert server.requests == []


def test_update_account_raises_for_an_account_that_is_not_an_object(server: MockServer) -> None:
    server.respond(Response.json(["acct-7"]))
    with pytest.raises(DecodeError):
        platform(server).update_account(account_id="acct-7", name="Route Planning")
    assert calls(server) == ["GET /v1/organization/acct-7"]


def test_delete_account(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_account(account_id="acct-7") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/organization/acct-7"]


def test_account_ids_are_encoded_in_paths(server: MockServer) -> None:
    server.respond(Response.json(ACCOUNT))
    root = platform(server)
    root.get_account(account_id="a#b c?d")
    assert calls(server) == ["GET /v1/organization/a%23b%20c%3Fd"]
    for account_id in ["", ".", "..", "a/b"]:
        with pytest.raises(InvalidError):
            root.delete_account(account_id=account_id)
    assert len(server.requests) == 1


def test_the_sample_round_trips_through_the_model() -> None:
    account = Account.model_validate_json(json.dumps(ACCOUNT))
    assert account.to_dict() == ACCOUNT
    assert json.loads(account.to_json()) == ACCOUNT


def test_account_reads_attribute_and_wire_names() -> None:
    assert Account.from_dict({"account_id": "acct-7"}) == Account.from_dict({"id": "acct-7"})
    assert Account(account_id="acct-7").to_dict() == {"id": "acct-7"}


def test_account_member_role_reads_unknown_strings_only() -> None:
    assert AccountMemberRole("auditor") is AccountMemberRole.UNKNOWN
    with pytest.raises(ValueError, match="is not a valid AccountMemberRole"):
        AccountMemberRole(1)  # type: ignore[arg-type]


def test_an_account_is_frozen() -> None:
    account = Account.from_dict(ACCOUNT)
    with pytest.raises(ValidationError):
        account.name = "Other"
