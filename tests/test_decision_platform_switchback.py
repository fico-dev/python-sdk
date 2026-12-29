import copy
import json
import math
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    ExperimentStatus,
    PollingOptions,
    RunStatus,
    StopIntent,
    SwitchbackPlan,
    SwitchbackPlanUnit,
    SwitchbackTest,
    SwitchbackTestMetadata,
)

# Imported under another name, so that pytest doesn't collect it as a test class.
from fico_sdk.decision import TestComparisonSingle as Comparison
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def samples(rust_file: str, type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name]
    return values


TEST, CREATED, COMPLETED, UPDATED, _ = samples("switchback", "SwitchbackTest")
"""A started switchback test with its runs, a new one, a completed one and an updated one, as Rust emits them."""

METADATA = samples("switchback", "SwitchbackTestMetadata")[0]
"""The metadata of a switchback test, as the Rust SDK emits it."""

RUN = TEST["runs"][0]
"""A run of the switchback test, as the Rust SDK emits it."""

TESTS = "/v1/applications/routing/experiments/switchback"
"""Path of the switchback tests of the `routing` workspace."""

COMPARISON = Comparison(baseline_instance_id="production", candidate_instance_id="candidate")

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)

NOT_FOUND = Response(404, b"switchback test not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def without_runs(test: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in test.items() if key != "runs"}


def test_create_switchback_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(CREATED))
    test = platform(server).create_switchback(
        workspace_id="routing",
        comparison=COMPARISON,
        unit_duration_minutes=60.0,
        units=2,
        switchback_id="switchback-1",
        name="Rainy days",
        description="Candidate against production.",
        start="2026-10-14T00:00:00Z",
    )

    assert calls(server) == [f"POST {TESTS}"]
    assert server.requests[0].json() == {
        "id": "switchback-1",
        "name": "Rainy days",
        "description": "Candidate against production.",
        "comparison": {"baseline_instance_id": "production", "candidate_instance_id": "candidate"},
        "generate_random_plan": {"unit_duration_minutes": 60.0, "units": 2, "start": "2026-10-14T00:00:00Z"},
    }
    assert test == SwitchbackTest.from_dict(CREATED)
    assert test.switchback_id == "switchback-1"
    assert test.status is ExperimentStatus.DRAFT
    assert test.comparison == COMPARISON
    assert test.plan is not None
    assert test.plan.start == datetime(2026, 10, 14, tzinfo=UTC)
    assert test.plan.units is not None
    first, second = test.plan.units
    assert (first.instance_id, first.index, first.duration_minutes) == ("candidate", 0, 60.0)
    assert (second.instance_id, second.index, second.duration_minutes) == ("production", 1, 60.0)
    assert test.workspace_id is None
    assert test.runs is None


@pytest.mark.parametrize(
    "unset",
    [{}, {"switchback_id": "", "name": "", "start": ""}],
    ids=["unset", "empty"],
)
def test_create_switchback_with_the_defaults(server: MockServer, unset: dict[str, Any]) -> None:
    server.respond(Response.json(CREATED))
    platform(server).create_switchback(
        workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=60, units=2, **unset
    )

    assert calls(server) == [f"POST {TESTS}"]
    body = server.requests[0].json()
    assert body["id"].startswith("switchback-")
    assert body == {
        "id": body["id"],
        "name": body["id"],
        "comparison": {"baseline_instance_id": "production", "candidate_instance_id": "candidate"},
        "generate_random_plan": {"unit_duration_minutes": 60.0, "units": 2},
    }


def test_create_switchback_sends_a_datetime_start_as_iso_8601(server: MockServer) -> None:
    server.respond(Response.json(CREATED))
    start = datetime(2026, 10, 14, 2, 0, 0, 500000, tzinfo=timezone(timedelta(hours=2)))
    platform(server).create_switchback(
        workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=60, units=2, start=start
    )
    assert server.requests[0].json()["generate_random_plan"]["start"] == "2026-10-14T02:00:00.500000+02:00"


@pytest.mark.parametrize(
    ("unit_duration_minutes", "units", "message"),
    [
        (0.99, 2, "`unit_duration_minutes` must be between 1 and 10080"),
        (10_080.01, 2, "`unit_duration_minutes` must be between 1 and 10080"),
        (60.0, 0, "`units` must be between 1 and 1000"),
        (60.0, 1001, "`units` must be between 1 and 1000"),
    ],
)
def test_create_switchback_checks_the_plan_ranges(
    server: MockServer, unit_duration_minutes: float, units: int, message: str
) -> None:
    with pytest.raises(InvalidError, match=message):
        platform(server).create_switchback(
            workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=unit_duration_minutes, units=units
        )
    assert server.requests == []


def test_create_switchback_refuses_a_duration_that_is_not_a_number(server: MockServer) -> None:
    with pytest.raises(ValueError, match="unit_duration_minutes"):
        platform(server).create_switchback(
            workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=math.nan, units=2
        )
    assert server.requests == []


@pytest.mark.parametrize("units", [-1, 2**33, 2.5])
def test_create_switchback_refuses_units_that_are_not_a_u32(server: MockServer, units: object) -> None:
    with pytest.raises(ValueError, match="units"):
        platform(server).create_switchback(
            workspace_id="routing",
            comparison=COMPARISON,
            unit_duration_minutes=60,
            units=units,  # type: ignore[arg-type]
        )
    assert server.requests == []


def test_create_switchback_accepts_the_bounds_of_the_ranges(server: MockServer) -> None:
    server.respond(Response.json(CREATED), Response.json(CREATED))
    root = platform(server)
    root.create_switchback(workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=1, units=1)
    root.create_switchback(workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=10_080, units=1000)

    plans = [request.json()["generate_random_plan"] for request in server.requests]
    assert plans == [
        {"unit_duration_minutes": 1.0, "units": 1},
        {"unit_duration_minutes": 10_080.0, "units": 1000},
    ]


@pytest.mark.parametrize(
    "start",
    [
        "tomorrow",
        "2026-10-14",
        "2026-10-14T00:00:00",
        "2026-10-14 00:00:00Z",
        "2026-02-29T00:00:00Z",
        # A `datetime` without a time zone, which RFC 3339 needs.
        datetime(2026, 10, 14),
    ],
)
def test_create_switchback_checks_that_start_is_an_rfc_3339_timestamp(
    server: MockServer, start: str | datetime
) -> None:
    with pytest.raises(InvalidError, match="`start` must be an RFC 3339 timestamp"):
        platform(server).create_switchback(
            workspace_id="routing", comparison=COMPARISON, unit_duration_minutes=60, units=2, start=start
        )
    assert server.requests == []


def test_get_switchback_reads_every_page_of_its_runs(server: MockServer) -> None:
    second = {**RUN, "id": "run-2", "application_instance_id": "production"}
    server.respond(
        Response.json({**without_runs(TEST), "grouped_distributional_summaries": []}),
        Response.json({"runs": [RUN], "next_page_token": "page-2"}),
        Response.json({"runs": [second]}),
    )
    test = platform(server).get_switchback(workspace_id="routing", switchback_id="switchback-1")

    assert calls(server) == [
        f"GET {TESTS}/switchback-1",
        f"GET {TESTS}/switchback-1/runs",
        f"GET {TESTS}/switchback-1/runs",
    ]
    assert server.requests[1].query == {"pagereturn": ["true"]}
    assert server.requests[2].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert test.status is ExperimentStatus.STARTED
    assert test.started_at == datetime(2026, 10, 14, tzinfo=UTC)
    assert test.completed_at is None
    assert test.runs is not None
    assert [run.id for run in test.runs] == ["run-1", "run-2"]
    assert test.runs[0].status is RunStatus.SUCCEEDED
    assert [run.instance_id for run in test.runs] == ["candidate", "production"]
    assert test.runs[0].experiment_id == "switchback-1"
    assert test == SwitchbackTest.from_dict({**TEST, "runs": [RUN, second]})


def test_get_switchback_without_runs(server: MockServer) -> None:
    server.respond(Response.json(without_runs(COMPLETED)), Response.json({}))
    test = platform(server).get_switchback(workspace_id="routing", switchback_id="switchback-1")
    assert test.runs == []
    assert test.completed_at == datetime(2026, 10, 15, 0, 0, 0, 250000, tzinfo=UTC)
    assert test == SwitchbackTest.from_dict(COMPLETED)


def test_get_switchback_raises_the_status_of_a_missing_test(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_switchback(workspace_id="routing", switchback_id="missing")
    assert caught.value.status == 404
    assert calls(server) == [f"GET {TESTS}/missing"]


def test_list_switchbacks_reads_every_page(server: MockServer) -> None:
    item = without_runs(CREATED)
    del item["plan"]
    server.respond(
        Response.json({"items": [item], "next_page_token": "page-2"}),
        Response.json({"items": [{**item, "id": "switchback-2"}]}),
    )
    tests = platform(server).list_switchbacks(workspace_id="routing")

    assert calls(server) == [f"GET {TESTS}", f"GET {TESTS}"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert [test.switchback_id for test in tests] == ["switchback-1", "switchback-2"]
    assert tests[0] == SwitchbackTest.from_dict(item)
    assert tests[0].plan is None
    assert tests[0].runs is None


def test_get_switchback_metadata(server: MockServer) -> None:
    server.respond(Response.json(METADATA))
    metadata = platform(server).get_switchback_metadata(workspace_id="routing", switchback_id="switchback-1")

    assert calls(server) == [f"GET {TESTS}/switchback-1/metadata"]
    assert metadata.switchback_id == "switchback-1"
    assert metadata.workspace_id == "routing"
    assert metadata.name == "Rainy days"
    assert metadata.description == "Candidate against production."
    assert metadata.created_at == datetime(2026, 10, 13, 14, tzinfo=UTC)
    assert metadata.status is ExperimentStatus.DRAFT
    assert metadata == SwitchbackTestMetadata.from_dict(METADATA)


def test_get_switchback_metadata_reads_an_unknown_status(server: MockServer) -> None:
    server.respond(Response.json({**METADATA, "status": "paused"}))
    metadata = platform(server).get_switchback_metadata(workspace_id="routing", switchback_id="switchback-1")
    assert metadata.status is ExperimentStatus.UNKNOWN


def test_start_switchback(server: MockServer) -> None:
    # The platform answers `304 Not Modified` when the test already started.
    server.respond(Response(204), Response(304))
    root = platform(server)
    assert root.start_switchback(workspace_id="routing", switchback_id="switchback-1") is None  # type: ignore[func-returns-value]
    root.start_switchback(workspace_id="routing", switchback_id="switchback-1")

    assert calls(server) == [f"PUT {TESTS}/switchback-1/start"] * 2
    assert [request.body for request in server.requests] == [b"", b""]


def test_stop_switchback_sends_the_intent(server: MockServer) -> None:
    server.respond(Response(204))
    assert (
        platform(server).stop_switchback(  # type: ignore[func-returns-value]
            workspace_id="routing", switchback_id="switchback-1", intent=StopIntent.CANCEL
        )
        is None
    )
    assert calls(server) == [f"PUT {TESTS}/switchback-1/stop"]
    assert server.requests[0].json() == {"intent": "cancel"}


def test_stop_switchback_polls_until_the_test_has_stopped(server: MockServer) -> None:
    server.respond(
        Response(204),
        Response.json({**METADATA, "status": "stopping"}),
        Response.json({**METADATA, "status": "completed"}),
    )
    platform(server).stop_switchback(
        workspace_id="routing", switchback_id="switchback-1", intent=StopIntent.COMPLETE, polling=FAST
    )
    assert calls(server) == [
        f"PUT {TESTS}/switchback-1/stop",
        f"GET {TESTS}/switchback-1/metadata",
        f"GET {TESTS}/switchback-1/metadata",
    ]
    assert server.requests[0].json() == {"intent": "complete"}


def test_stop_switchback_raises_when_polling_runs_out_of_tries(server: MockServer) -> None:
    server.respond(Response(204))
    server.default(Response.json({**METADATA, "status": "stopping"}))
    with pytest.raises(WaitError):
        platform(server).stop_switchback(
            workspace_id="routing", switchback_id="switchback-1", intent=StopIntent.COMPLETE, polling=FAST
        )


def test_update_switchback_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json({**UPDATED, "name": "Sunny days"}))
    test = platform(server).update_switchback(
        workspace_id="routing",
        switchback_id="switchback-1",
        name="Sunny days",
        description="Version 2 against production.",
    )

    assert calls(server) == [f"PATCH {TESTS}/switchback-1"]
    assert server.requests[0].json() == {"name": "Sunny days", "description": "Version 2 against production."}
    assert test.name == "Sunny days"
    assert test.description == "Version 2 against production."
    assert test.updated_at == datetime(2026, 10, 13, 15, tzinfo=UTC)
    assert test.status is None


def test_update_switchback_sends_only_the_fields_that_are_set(server: MockServer) -> None:
    server.respond(Response.json(UPDATED))
    test = platform(server).update_switchback(
        workspace_id="routing", switchback_id="switchback-1", description="Version 2 against production."
    )
    assert server.requests[0].json() == {"description": "Version 2 against production."}
    assert test == SwitchbackTest.from_dict(UPDATED)


def test_update_switchback_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_switchback(workspace_id="routing", switchback_id="switchback-1")
    assert server.requests == []


def test_delete_switchback(server: MockServer) -> None:
    server.respond(Response(204))
    assert platform(server).delete_switchback(workspace_id="routing", switchback_id="switchback-1") is None  # type: ignore[func-returns-value]
    assert calls(server) == [f"DELETE {TESTS}/switchback-1"]


def test_delete_switchback_polls_until_the_test_is_gone(server: MockServer) -> None:
    server.respond(Response(204), Response.json({**METADATA, "status": "deleting"}), NOT_FOUND)
    platform(server).delete_switchback(workspace_id="routing", switchback_id="switchback-1", polling=FAST)
    assert calls(server) == [
        f"DELETE {TESTS}/switchback-1",
        f"GET {TESTS}/switchback-1/metadata",
        f"GET {TESTS}/switchback-1/metadata",
    ]


def test_delete_switchback_raises_a_failed_delete(server: MockServer) -> None:
    server.respond(Response(204), Response.json({**METADATA, "status": "delete-failed"}))
    with pytest.raises(WaitError, match="could not delete the switchback test"):
        platform(server).delete_switchback(workspace_id="routing", switchback_id="switchback-1", polling=FAST)


@pytest.mark.parametrize(
    "model",
    [SwitchbackTest, SwitchbackTestMetadata, Comparison, SwitchbackPlan, SwitchbackPlanUnit],
    ids=lambda model: model.__name__,
)
def test_the_samples_round_trip_through_the_models(model: type[SwitchbackTest]) -> None:
    for sample in samples("switchback", model.__name__):
        value = model.model_validate_json(json.dumps(sample))
        assert value.to_dict() == sample
        assert json.loads(value.to_json()) == sample


def test_models_read_attribute_and_wire_names() -> None:
    by_name = {"switchback_id": "switchback-1", "workspace_id": "routing"}
    by_wire = {"id": "switchback-1", "app_id": "routing"}
    assert SwitchbackTest.from_dict(by_name) == SwitchbackTest.from_dict(by_wire)
    assert SwitchbackTestMetadata.from_dict(by_name) == SwitchbackTestMetadata.from_dict(by_wire)
    assert SwitchbackTest.from_dict(by_name).to_dict() == by_wire


def test_responses_are_frozen_and_the_comparison_is_mutable() -> None:
    test = SwitchbackTest.from_dict(TEST)
    with pytest.raises(ValidationError):
        test.name = "Other"
    comparison = copy.deepcopy(COMPARISON)
    comparison.candidate_instance_id = "canary"
    assert comparison.to_dict() == {"baseline_instance_id": "production", "candidate_instance_id": "canary"}
