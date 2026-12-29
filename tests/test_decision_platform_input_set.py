import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    DEFAULT_INSTANCE_ID,
    ContentFormat,
    InputSet,
    ManagedInput,
    PollingOptions,
)
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def samples(rust_file: str, type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name]
    return values


WEEKDAYS, LAST_WEEK = samples("input_set", "InputSet")
"""An input set of managed inputs and one of runs, as the Rust SDK emits them."""

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that checks right away and often."""

INPUT_SETS = "/v1/applications/routing/experiments/inputsets"
NOT_FOUND = Response(404, b"input set not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_input_set_sends_every_parameter_of_a_time_range(server: MockServer) -> None:
    server.respond(Response.json(LAST_WEEK))
    input_set = platform(server).create_input_set(
        workspace_id="routing",
        input_set_id="last-week",
        name="Last week",
        description="Runs of the production instance.",
        instance_id="production",
        start_time=datetime(2026, 9, 24, tzinfo=UTC),
        end_time="2026-10-01T00:00:00.5-05:00",
        maximum_runs=10,
    )

    assert calls(server) == [f"POST {INPUT_SETS}"]
    assert server.requests[0].json() == {
        "id": "last-week",
        "name": "Last week",
        "description": "Runs of the production instance.",
        "instance_id": "production",
        "start_time": "2026-09-24T00:00:00+00:00",
        "end_time": "2026-10-01T00:00:00.5-05:00",
        "maximum_runs": 10,
    }
    assert input_set == InputSet.from_dict(LAST_WEEK)


def test_create_input_set_from_runs(server: MockServer) -> None:
    server.respond(Response.json(LAST_WEEK))
    platform(server).create_input_set(workspace_id="routing", input_set_id="last-week", run_ids=["run-1", "run-2"])
    assert server.requests[0].json() == {"id": "last-week", "name": "last-week", "run_ids": ["run-1", "run-2"]}


def test_create_input_set_from_managed_inputs(server: MockServer) -> None:
    server.respond(Response.json(WEEKDAYS))
    input_set = platform(server).create_input_set(
        workspace_id="routing",
        input_set_id="weekdays",
        name="Weekdays",
        inputs=[ManagedInput(managed_input_id="monday"), ManagedInput(managed_input_id="tuesday", name="Tuesday")],
    )

    assert server.requests[0].json() == {
        "id": "weekdays",
        "name": "Weekdays",
        "inputs": [{"id": "monday"}, {"id": "tuesday", "name": "Tuesday"}],
    }
    assert [managed_input.managed_input_id for managed_input in input_set.inputs] == ["monday", "tuesday"]


@pytest.mark.parametrize(
    ("workspace", "instance_id"),
    [({"id": "routing", "default_instance": "production"}, "production"), ({"id": "routing"}, "latest")],
)
def test_create_input_set_reads_the_workspace_s_default_instance(
    server: MockServer, workspace: dict[str, Any], instance_id: str
) -> None:
    server.respond(Response.json(workspace), Response.json(LAST_WEEK))
    platform(server).create_input_set(workspace_id="routing", input_set_id="last-week", instance_id=DEFAULT_INSTANCE_ID)

    assert calls(server) == ["GET /v1/applications/routing", f"POST {INPUT_SETS}"]
    assert server.requests[1].json()["instance_id"] == instance_id


def test_create_input_set_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(LAST_WEEK))
    platform(server).create_input_set(workspace_id="routing", run_ids=["run-1"])

    body = server.requests[0].json()
    assert body["id"].startswith("input-set-")
    assert body == {"id": body["id"], "name": body["id"], "run_ids": ["run-1"]}


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({}, "set one source"),
        ({"instance_id": "", "run_ids": [], "inputs": []}, "set one source"),
        ({"instance_id": "production", "run_ids": ["run-1"]}, "set only one source"),
        ({"end_time": "2026-10-20T00:00:00Z", "inputs": [ManagedInput(managed_input_id="monday")]}, "set only one"),
        ({"run_ids": [f"run-{index}" for index in range(21)]}, "`run_ids` has 21 items"),
        ({"instance_id": "production", "maximum_runs": 1001}, "`maximum_runs` is 1001"),
    ],
)
def test_create_input_set_needs_one_source_within_the_limits(
    server: MockServer, kwargs: dict[str, Any], message: str
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).create_input_set(workspace_id="routing", **kwargs)
    assert server.requests == []


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"start_time": "2026-09-24"}, "start_time"),
        ({"end_time": datetime(2026, 10, 1)}, "end_time"),
    ],
)
def test_create_input_set_needs_rfc3339_timestamps(server: MockServer, kwargs: dict[str, Any], field: str) -> None:
    with pytest.raises(InvalidError, match=f"`{field}` must be an RFC 3339 timestamp"):
        platform(server).create_input_set(workspace_id="routing", instance_id="production", **kwargs)
    assert server.requests == []


def test_get_input_set(server: MockServer) -> None:
    server.respond(Response.json({**WEEKDAYS, "unmodeled": "ignored"}))
    input_set = platform(server).get_input_set(workspace_id="routing", input_set_id="weekdays")

    assert calls(server) == [f"GET {INPUT_SETS}/weekdays"]
    assert input_set.input_set_id == "weekdays"
    assert input_set.workspace_id == "routing"
    assert input_set.name == "Weekdays"
    assert input_set.description == "Orders of each weekday."
    assert input_set.input_ids == []
    assert input_set.created_at == datetime(2026, 10, 1, 12, 0, 0, 123456, tzinfo=UTC)
    assert input_set.updated_at == datetime(2026, 10, 2, 8, 15, tzinfo=UTC)
    monday, tuesday = input_set.inputs
    assert monday.managed_input_id == "monday"
    assert monday.name == "Monday"
    assert monday.upload_id == "upload-1"
    assert monday.run_id is None
    assert monday.format is not None
    assert monday.format.format_input.input_type is ContentFormat.JSON
    assert monday.format.format_output is not None
    assert monday.format.format_output.output_type is ContentFormat.JSON
    assert monday.created_at == datetime(2026, 10, 1, 12, tzinfo=UTC)
    assert tuesday == ManagedInput(managed_input_id="tuesday", name="Tuesday", description="")
    assert input_set == InputSet.from_dict(WEEKDAYS)


def test_get_input_set_raises_the_status_of_a_missing_input_set(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_input_set(workspace_id="routing", input_set_id="missing")
    assert caught.value.status == 404


def test_list_input_sets_reads_every_page(server: MockServer) -> None:
    server.respond(
        Response.json({"items": [LAST_WEEK], "next_page_token": "page-2"}),
        Response.json({"items": [WEEKDAYS]}),
    )
    input_sets = platform(server).list_input_sets(workspace_id="routing")

    assert calls(server) == [f"GET {INPUT_SETS}", f"GET {INPUT_SETS}"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert input_sets == [InputSet.from_dict(LAST_WEEK), InputSet.from_dict(WEEKDAYS)]


def test_update_input_set_sends_every_parameter(server: MockServer) -> None:
    current = {**WEEKDAYS, "unmodeled": {"kept": True}}
    friday = {"id": "friday", "name": "Friday"}
    updated = {**WEEKDAYS, "name": "Workweek", "description": "", "inputs": [friday]}
    server.respond(Response.json(current), Response.json(updated))
    input_set = platform(server).update_input_set(
        workspace_id="routing",
        input_set_id="weekdays",
        name="Workweek",
        description="",
        inputs=[ManagedInput(managed_input_id="friday", name="Friday")],
    )

    assert calls(server) == [f"GET {INPUT_SETS}/weekdays", f"PUT {INPUT_SETS}/weekdays"]
    assert server.requests[1].json() == {**current, "name": "Workweek", "description": "", "inputs": [friday]}
    assert input_set == InputSet.from_dict(updated)


def test_update_input_set_removes_the_managed_inputs_with_an_empty_list(server: MockServer) -> None:
    server.respond(Response.json(WEEKDAYS), Response.json({**WEEKDAYS, "inputs": []}))
    input_set = platform(server).update_input_set(workspace_id="routing", input_set_id="weekdays", inputs=[])
    assert server.requests[1].json() == {**WEEKDAYS, "inputs": []}
    assert input_set.inputs == []


def test_update_input_set_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_input_set(workspace_id="routing", input_set_id="weekdays")
    assert server.requests == []


def test_delete_input_set(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_input_set(workspace_id="routing", input_set_id="last-week") is None  # type: ignore[func-returns-value]
    assert calls(server) == [f"DELETE {INPUT_SETS}/last-week"]


def test_delete_input_set_polls_until_the_input_set_is_gone(server: MockServer) -> None:
    server.respond(Response(204), Response.json(LAST_WEEK), NOT_FOUND)
    platform(server).delete_input_set(workspace_id="routing", input_set_id="last-week", polling=FAST)
    assert calls(server) == [
        f"DELETE {INPUT_SETS}/last-week",
        f"GET {INPUT_SETS}/last-week",
        f"GET {INPUT_SETS}/last-week",
    ]


def test_delete_input_set_raises_when_polling_runs_out(server: MockServer) -> None:
    server.respond(Response(204))
    server.default(Response.json(LAST_WEEK))
    with pytest.raises(WaitError):
        platform(server).delete_input_set(workspace_id="routing", input_set_id="last-week", polling=FAST)


def test_the_samples_round_trip_through_the_models() -> None:
    for value in samples("input_set", "InputSet"):
        input_set = InputSet.model_validate_json(json.dumps(value))
        assert input_set.to_dict() == value
        assert json.loads(input_set.to_json()) == value
    for value in samples("input_set", "ManagedInput"):
        assert ManagedInput.from_dict(value).to_dict() == value


def test_the_models_read_attribute_and_wire_names() -> None:
    fields = {
        "name": "Last week",
        "description": "",
        "input_ids": ["run-1"],
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
    }
    by_name = InputSet.from_dict(
        {"input_set_id": "last-week", "workspace_id": "routing", "inputs": [{"managed_input_id": "monday"}], **fields}
    )
    by_alias = InputSet.from_dict({"id": "last-week", "app_id": "routing", "inputs": [{"id": "monday"}], **fields})
    assert by_name == by_alias
    assert by_name.to_dict() == {"id": "last-week", "app_id": "routing", "inputs": [{"id": "monday"}], **fields}


def test_an_input_set_is_frozen_and_a_managed_input_is_not() -> None:
    input_set = InputSet.from_dict(WEEKDAYS)
    with pytest.raises(ValidationError):
        input_set.name = "Other"
    managed_input = ManagedInput(managed_input_id="monday")
    managed_input.description = "Orders of a Monday."
    assert managed_input.to_dict() == {"id": "monday", "description": "Orders of a Monday."}
