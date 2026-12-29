import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from fico_sdk.decision import ContentFormat, ManagedInput
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def samples(rust_file: str, type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name]
    return values


MONDAY, TUESDAY, _ = samples("input_set", "ManagedInput")
"""A managed input of an upload and one of a run's input, as the Rust SDK emits them."""

INPUTS = "/v1/applications/routing/inputs"
NOT_FOUND = Response(404, b"input not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_managed_input_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(TUESDAY, status=201))
    managed_input = platform(server).create_managed_input(
        workspace_id="routing",
        managed_input_id="tuesday",
        name="Tuesday",
        description="",
        upload_id="",
        run_id="run-1",
        content_format=ContentFormat.MULTI_FILE,
    )

    assert calls(server) == [f"POST {INPUTS}"]
    assert server.requests[0].json() == {
        "id": "tuesday",
        "name": "Tuesday",
        "description": "",
        "run_id": "run-1",
        "format": {"input": {"type": "multi-file"}, "output": {"type": "multi-file"}},
    }
    assert managed_input == ManagedInput.from_dict(TUESDAY)


def test_create_managed_input_from_an_upload(server: MockServer) -> None:
    server.respond(Response.json(MONDAY, status=201))
    managed_input = platform(server).create_managed_input(
        workspace_id="routing",
        managed_input_id="monday",
        name="Monday",
        description="Orders of a Monday.",
        upload_id="upload-1",
    )

    assert server.requests[0].json() == {
        "id": "monday",
        "name": "Monday",
        "description": "Orders of a Monday.",
        "upload_id": "upload-1",
        "format": {"input": {"type": "json"}, "output": {"type": "json"}},
    }
    assert managed_input.upload_id == "upload-1"


def test_create_managed_input_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(MONDAY, status=201))
    platform(server).create_managed_input(workspace_id="routing", upload_id="upload-1")

    body = server.requests[0].json()
    assert body["id"].startswith("managed-input-")
    assert body == {
        "id": body["id"],
        "name": body["id"],
        "upload_id": "upload-1",
        "format": {"input": {"type": "json"}, "output": {"type": "json"}},
    }


@pytest.mark.parametrize(
    "kwargs",
    [{}, {"upload_id": "", "run_id": ""}, {"upload_id": "upload-1", "run_id": "run-1"}],
)
def test_create_managed_input_needs_exactly_one_source(server: MockServer, kwargs: dict[str, Any]) -> None:
    with pytest.raises(InvalidError, match="exactly one of `upload_id` and `run_id`"):
        platform(server).create_managed_input(workspace_id="routing", managed_input_id="monday", **kwargs)
    assert server.requests == []


def test_create_managed_input_refuses_an_unknown_content_format(server: MockServer) -> None:
    with pytest.raises(ValueError, match="content_format") as caught:
        platform(server).create_managed_input(
            workspace_id="routing", upload_id="upload-1", content_format=ContentFormat.UNKNOWN
        )
    assert not isinstance(caught.value, InvalidError)
    assert server.requests == []


def test_get_managed_input(server: MockServer) -> None:
    server.respond(Response.json({**MONDAY, "app_id": "routing", "run_id": ""}))
    managed_input = platform(server).get_managed_input(workspace_id="routing", managed_input_id="monday")

    assert calls(server) == [f"GET {INPUTS}/monday"]
    assert managed_input.managed_input_id == "monday"
    assert managed_input.name == "Monday"
    assert managed_input.description == "Orders of a Monday."
    assert managed_input.upload_id == "upload-1"
    assert managed_input.run_id == ""
    assert managed_input.format is not None
    assert managed_input.format.format_input.input_type is ContentFormat.JSON
    assert managed_input.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert managed_input.updated_at == datetime(2026, 10, 1, 12, 30, tzinfo=UTC)


def test_get_managed_input_reads_an_unknown_content_format(server: MockServer) -> None:
    server.respond(Response.json({**MONDAY, "format": {"input": {"type": "parquet"}}}))
    managed_input = platform(server).get_managed_input(workspace_id="routing", managed_input_id="monday")
    assert managed_input.format is not None
    assert managed_input.format.format_input.input_type is ContentFormat.UNKNOWN


def test_get_managed_input_raises_the_status_of_a_missing_managed_input(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_managed_input(workspace_id="routing", managed_input_id="missing")
    assert caught.value.status == 404


def test_list_managed_inputs_reads_every_page(server: MockServer) -> None:
    server.respond(
        Response.json({"items": [MONDAY], "next_page_token": "page-2"}),
        Response.json({"items": [TUESDAY]}),
    )
    managed_inputs = platform(server).list_managed_inputs(workspace_id="routing")

    assert calls(server) == [f"GET {INPUTS}", f"GET {INPUTS}"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert managed_inputs == [ManagedInput.from_dict(MONDAY), ManagedInput.from_dict(TUESDAY)]


def test_update_managed_input_sends_every_parameter(server: MockServer) -> None:
    current = {**MONDAY, "app_id": "routing"}
    updated = {**MONDAY, "name": "Busy Monday", "description": ""}
    server.respond(Response.json(current), Response.json(updated))
    managed_input = platform(server).update_managed_input(
        workspace_id="routing", managed_input_id="monday", name="Busy Monday", description=""
    )

    assert calls(server) == [f"GET {INPUTS}/monday", f"PUT {INPUTS}/monday"]
    assert server.requests[1].json() == {**current, "name": "Busy Monday", "description": ""}
    assert managed_input == ManagedInput.from_dict(updated)


def test_update_managed_input_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_managed_input(workspace_id="routing", managed_input_id="monday")
    assert server.requests == []


def test_delete_managed_input(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_managed_input(workspace_id="routing", managed_input_id="monday") is None  # type: ignore[func-returns-value]
    assert calls(server) == [f"DELETE {INPUTS}/monday"]


def test_a_managed_input_reads_attribute_and_wire_names() -> None:
    assert ManagedInput.from_dict({"managed_input_id": "monday"}) == ManagedInput.from_dict({"id": "monday"})
    assert ManagedInput(managed_input_id="monday", run_id="run-1").to_dict() == {"id": "monday", "run_id": "run-1"}
