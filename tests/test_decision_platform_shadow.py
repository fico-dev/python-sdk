import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    ExperimentStatus,
    PollingOptions,
    ShadowTest,
    ShadowTestMetadata,
    StartEvents,
    StopIntent,
    TerminationEvents,
)

# Imported under another name, since pytest would collect a `Test…` class as a test class.
from fico_sdk.decision import TestComparison as Comparison
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def samples(rust_file: str, type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name]
    return values


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`."""
    return samples(rust_file, type_name)[0]


SHADOW = sample("shadow", "ShadowTest")
"""A completed shadow test with its runs, as the Rust SDK emits it."""

CREATED = {key: value for key, value in SHADOW.items() if key not in ("runs", "completed_at")} | {"status": "draft"}
"""A shadow test as the platform answers a create or a list: without runs."""

METADATA = sample("shadow", "ShadowTestMetadata")
"""The metadata of a started shadow test, as the Rust SDK emits it."""

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that checks right away and often."""

SHADOWS = "/v1/applications/routing/experiments/shadow"
SHADOW_PATH = f"{SHADOWS}/shadow-1"

NOT_FOUND = Response(404, b"shadow test not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def comparison(baseline: str, *candidates: str) -> Comparison:
    return Comparison(baseline_instance_id=baseline, candidate_instance_ids=list(candidates))


def with_status(status: str) -> dict[str, Any]:
    """Return `METADATA` with `status`."""
    return {**METADATA, "status": status}


def test_create_shadow_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(CREATED))
    shadow = platform(server).create_shadow(
        workspace_id="routing",
        comparisons=[comparison("production", "staging", "canary"), comparison("legacy", "next")],
        termination_events=TerminationEvents(maximum_runs=100, time=datetime(2026, 10, 20, 14, tzinfo=UTC)),
        shadow_id="shadow-1",
        name="Faster routes",
        description="Staging and canary against production.",
        start_events=StartEvents(time=datetime(2026, 10, 14, 8, tzinfo=timezone(timedelta(hours=2)))),
    )

    assert calls(server) == [f"POST {SHADOWS}"]
    # The comparisons go as a map from each baseline to its candidates.
    assert server.requests[0].json() == {
        "id": "shadow-1",
        "name": "Faster routes",
        "description": "Staging and canary against production.",
        "comparisons": {"production": ["staging", "canary"], "legacy": ["next"]},
        "termination_events": {"maximum_runs": 100, "time": "2026-10-20T14:00:00Z"},
        "start_events": {"time": "2026-10-14T08:00:00+02:00"},
    }
    assert shadow == ShadowTest.from_dict(CREATED)
    assert shadow.status is ExperimentStatus.DRAFT
    assert shadow.runs is None


def test_create_shadow_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(CREATED))
    platform(server).create_shadow(
        workspace_id="routing",
        comparisons=[comparison("production", "staging")],
        termination_events=TerminationEvents(maximum_runs=1),
    )

    assert calls(server) == [f"POST {SHADOWS}"]
    body = server.requests[0].json()
    assert body["id"].startswith("shadow-")
    assert body == {
        "id": body["id"],
        "name": body["id"],
        "comparisons": {"production": ["staging"]},
        "termination_events": {"maximum_runs": 1},
    }


def test_create_shadow_sends_start_events_without_a_time(server: MockServer) -> None:
    server.respond(Response.json(CREATED))
    platform(server).create_shadow(
        workspace_id="routing",
        comparisons=[comparison("production", "staging")],
        termination_events=TerminationEvents(maximum_runs=10),
        shadow_id="shadow-1",
        start_events=StartEvents(),
    )
    assert server.requests[0].json()["start_events"] == {}


@pytest.mark.parametrize("maximum_runs", [0, 301])
def test_create_shadow_needs_between_1_and_300_maximum_runs(server: MockServer, maximum_runs: int) -> None:
    with pytest.raises(InvalidError, match="`termination_events.maximum_runs` must be between 1 and 300"):
        platform(server).create_shadow(
            workspace_id="routing",
            comparisons=[comparison("production", "staging")],
            termination_events=TerminationEvents(maximum_runs=maximum_runs),
        )
    assert server.requests == []


def test_maximum_runs_is_unsigned() -> None:
    with pytest.raises(ValidationError):
        TerminationEvents(maximum_runs=-1)


@pytest.mark.parametrize(
    ("field", "termination_events", "start_events"),
    [
        ("termination_events.time", TerminationEvents(maximum_runs=10, time=datetime(2026, 10, 20, 14)), None),
        ("start_events.time", TerminationEvents(maximum_runs=10), StartEvents(time=datetime(2026, 10, 14, 8))),
    ],
)
def test_create_shadow_needs_times_with_a_time_zone(
    server: MockServer,
    field: str,
    termination_events: TerminationEvents,
    start_events: StartEvents | None,
) -> None:
    # A `datetime` without a time zone is not an RFC 3339 timestamp, which the Rust SDK checks.
    with pytest.raises(InvalidError, match=f"`{field}` must be an RFC 3339 timestamp"):
        platform(server).create_shadow(
            workspace_id="routing",
            comparisons=[comparison("production", "staging")],
            termination_events=termination_events,
            start_events=start_events,
        )
    assert server.requests == []


def test_create_shadow_rejects_a_baseline_in_two_comparisons(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="baseline instance `production` is in more than one comparison"):
        platform(server).create_shadow(
            workspace_id="routing",
            comparisons=[comparison("production", "staging"), comparison("production", "canary")],
            termination_events=TerminationEvents(maximum_runs=10),
        )
    assert server.requests == []


def test_get_shadow_reads_every_page_of_its_runs(server: MockServer) -> None:
    first, second = SHADOW["runs"]
    without_runs = {key: value for key, value in SHADOW.items() if key != "runs"}
    server.respond(
        Response.json(without_runs),
        Response.json({"runs": [first], "next_page_token": "page-2"}),
        Response.json({"runs": [second]}),
    )
    shadow = platform(server).get_shadow(workspace_id="routing", shadow_id="shadow-1")

    assert calls(server) == [f"GET {SHADOW_PATH}", f"GET {SHADOW_PATH}/runs", f"GET {SHADOW_PATH}/runs"]
    assert server.requests[1].query == {"pagereturn": ["true"]}
    assert server.requests[2].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}

    assert shadow.shadow_id == "shadow-1"
    assert shadow.name == "Faster routes"
    assert shadow.description == "Staging and canary against production."
    assert shadow.workspace_id == "routing"
    assert shadow.created_at == datetime(2026, 10, 13, 14, tzinfo=UTC)
    assert shadow.updated_at == datetime(2026, 10, 13, 15, tzinfo=UTC)
    assert shadow.status is ExperimentStatus.COMPLETED
    assert shadow.completed_at == datetime(2026, 10, 20, 14, 0, 0, 123456, tzinfo=UTC)
    assert shadow.comparisons == [comparison("production", "staging", "canary"), comparison("legacy", "next")]
    assert shadow.start_events == StartEvents(time=datetime(2026, 10, 14, 6, tzinfo=UTC))
    assert shadow.termination_events == TerminationEvents(maximum_runs=100, time=datetime(2026, 10, 20, 14, tzinfo=UTC))
    assert shadow.grouped_distributional_summaries is not None
    summary = shadow.grouped_distributional_summaries[0]
    assert summary["group_values"] == ["production", "v1"]
    assert summary["indicator_distributions"]["cost"]["mean"] == 11.25
    assert shadow.runs is not None
    assert [(run.id, run.instance_id) for run in shadow.runs] == [("run-1", "production"), ("run-2", "staging")]
    assert shadow == ShadowTest.from_dict(SHADOW)


def test_get_shadow_reads_a_failed_shadow_test_without_runs(server: MockServer) -> None:
    failed = {
        **CREATED,
        "status": "failed",
        "completed_at": "2026-10-13T16:00:00.123456789Z",
        "grouped_distributional_summaries": None,
    }
    server.respond(Response.json(failed), Response.json({"runs": []}))
    shadow = platform(server).get_shadow(workspace_id="routing", shadow_id="shadow-1")

    assert shadow.status is ExperimentStatus.FAILED
    # The Rust SDK keeps the nanoseconds; the `datetime` keeps the microseconds.
    assert shadow.completed_at == datetime(2026, 10, 13, 16, 0, 0, 123456, tzinfo=UTC)
    assert shadow.grouped_distributional_summaries is None
    assert shadow.runs == []


def test_get_shadow_raises_the_status_of_a_missing_shadow_test(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_shadow(workspace_id="routing", shadow_id="missing")
    assert caught.value.status == 404


def test_list_shadows_reads_every_page(server: MockServer) -> None:
    second = {**CREATED, "id": "shadow-2"}
    server.respond(
        Response.json({"items": [CREATED], "next_page_token": "page-2"}),
        Response.json({"items": [second]}),
    )
    shadows = platform(server).list_shadows(workspace_id="routing")

    assert calls(server) == [f"GET {SHADOWS}", f"GET {SHADOWS}"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert [shadow.shadow_id for shadow in shadows] == ["shadow-1", "shadow-2"]
    assert shadows[0] == ShadowTest.from_dict(CREATED)
    assert all(shadow.runs is None for shadow in shadows)


def test_get_shadow_metadata(server: MockServer) -> None:
    server.respond(Response.json(METADATA))
    metadata = platform(server).get_shadow_metadata(workspace_id="routing", shadow_id="shadow-1")

    assert calls(server) == [f"GET {SHADOW_PATH}/metadata"]
    assert metadata.shadow_id == "shadow-1"
    assert metadata.name == "Faster routes"
    assert metadata.description == "Staging and canary against production."
    assert metadata.workspace_id == "routing"
    assert metadata.created_at == datetime(2026, 10, 13, 14, tzinfo=UTC)
    assert metadata.updated_at == datetime(2026, 10, 13, 15, tzinfo=UTC)
    assert metadata.status is ExperimentStatus.STARTED
    assert metadata.to_dict() == METADATA


def test_get_shadow_metadata_reads_an_unknown_status(server: MockServer) -> None:
    server.respond(Response.json(with_status("paused")))
    metadata = platform(server).get_shadow_metadata(workspace_id="routing", shadow_id="shadow-1")
    assert metadata.status is ExperimentStatus.UNKNOWN


def test_start_shadow(server: MockServer) -> None:
    # The platform answers `304 Not Modified` when the shadow test already started.
    server.respond(Response(204), Response(304))
    root = platform(server)
    assert root.start_shadow(workspace_id="routing", shadow_id="shadow-1") is None  # type: ignore[func-returns-value]
    root.start_shadow(workspace_id="routing", shadow_id="shadow-1")

    assert calls(server) == [f"PUT {SHADOW_PATH}/start", f"PUT {SHADOW_PATH}/start"]
    assert all(request.body == b"" for request in server.requests)


def test_stop_shadow_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response(204), Response.json(with_status("stopping")), Response.json(with_status("canceled")))
    platform(server).stop_shadow(workspace_id="routing", shadow_id="shadow-1", intent=StopIntent.CANCEL, polling=FAST)

    assert calls(server) == [
        f"PUT {SHADOW_PATH}/stop",
        f"GET {SHADOW_PATH}/metadata",
        f"GET {SHADOW_PATH}/metadata",
    ]
    assert server.requests[0].json() == {"intent": "cancel"}


def test_stop_shadow_without_polling(server: MockServer) -> None:
    server.respond(Response(204))
    assert (
        platform(server).stop_shadow(  # type: ignore[func-returns-value]
            workspace_id="routing", shadow_id="shadow-1", intent=StopIntent.COMPLETE
        )
        is None
    )

    assert calls(server) == [f"PUT {SHADOW_PATH}/stop"]
    assert server.requests[0].json() == {"intent": "complete"}


def test_stop_shadow_raises_when_polling_runs_out_of_tries(server: MockServer) -> None:
    server.respond(Response(204))
    server.default(Response.json(with_status("stopping")))
    with pytest.raises(WaitError):
        platform(server).stop_shadow(
            workspace_id="routing", shadow_id="shadow-1", intent=StopIntent.CANCEL, polling=FAST
        )


def test_stop_intents_have_no_unknown_value() -> None:
    assert [intent.value for intent in StopIntent] == ["complete", "cancel"]
    with pytest.raises(ValueError, match="'pause' is not a valid StopIntent"):
        StopIntent("pause")


def test_update_shadow_sends_every_parameter(server: MockServer) -> None:
    # The platform answers an update with these fields only.
    updated = {
        "id": "shadow-1",
        "name": "Fastest routes",
        "description": "",
        "created_at": "2026-10-13T14:00:00Z",
        "updated_at": "2026-10-13T16:00:00Z",
    }
    server.respond(Response.json(updated))
    shadow = platform(server).update_shadow(
        workspace_id="routing",
        shadow_id="shadow-1",
        name="Fastest routes",
        description="",
    )

    assert calls(server) == [f"PATCH {SHADOW_PATH}"]
    assert server.requests[0].json() == {"name": "Fastest routes", "description": ""}
    assert shadow == ShadowTest.from_dict(updated)
    assert shadow.updated_at == datetime(2026, 10, 13, 16, tzinfo=UTC)
    assert shadow.status is None


def test_update_shadow_sends_only_the_fields_that_are_set(server: MockServer) -> None:
    server.respond(Response.json(samples("shadow", "ShadowTest")[1]))
    platform(server).update_shadow(workspace_id="routing", shadow_id="shadow-1", description="New description.")
    assert server.requests[0].json() == {"description": "New description."}


def test_update_shadow_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="an update needs `name` or `description`"):
        platform(server).update_shadow(workspace_id="routing", shadow_id="shadow-1")
    assert server.requests == []


def test_delete_shadow(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_shadow(workspace_id="routing", shadow_id="shadow-1") is None  # type: ignore[func-returns-value]
    assert calls(server) == [f"DELETE {SHADOW_PATH}"]


def test_delete_shadow_polls_until_the_shadow_test_is_gone(server: MockServer) -> None:
    server.respond(Response(204), Response.json(with_status("deleting")), NOT_FOUND)
    platform(server).delete_shadow(workspace_id="routing", shadow_id="shadow-1", polling=FAST)
    assert calls(server) == [
        f"DELETE {SHADOW_PATH}",
        f"GET {SHADOW_PATH}/metadata",
        f"GET {SHADOW_PATH}/metadata",
    ]


def test_delete_shadow_raises_a_failed_delete(server: MockServer) -> None:
    server.respond(Response(204), Response.json(with_status("delete-failed")))
    with pytest.raises(WaitError, match="could not delete the shadow test"):
        platform(server).delete_shadow(workspace_id="routing", shadow_id="shadow-1", polling=FAST)
    assert len(server.requests) == 2


@pytest.mark.parametrize(
    "model",
    [ShadowTest, ShadowTestMetadata, Comparison, StartEvents, TerminationEvents],
    ids=lambda model: model.__name__,
)
def test_the_samples_round_trip_through_the_models(model: type[ShadowTest]) -> None:
    for value in samples("shadow", model.__name__):
        assert model.from_dict(value).to_dict() == value


def test_models_read_attribute_and_wire_names() -> None:
    by_name = ShadowTestMetadata(shadow_id="shadow-1", workspace_id="routing")
    by_wire = ShadowTestMetadata.from_dict({"id": "shadow-1", "app_id": "routing"})
    assert by_name == by_wire
    assert by_name.to_dict() == {"id": "shadow-1", "app_id": "routing"}


def test_the_shadow_test_is_frozen_and_its_inputs_are_not() -> None:
    shadow = ShadowTest.from_dict(CREATED)
    with pytest.raises(ValidationError):
        shadow.name = "Renamed"
    events = TerminationEvents(maximum_runs=10)
    events.maximum_runs = 20
    assert events.to_dict() == {"maximum_runs": 20}
