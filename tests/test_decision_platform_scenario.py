import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from fico_sdk._models import FicoModel
from fico_sdk.decision import (
    ExperimentStatus,
    PollingOptions,
    Run,
    Scenario,
    ScenarioConfiguration,
    ScenarioInput,
    ScenarioInputType,
    ScenarioTest,
    ScenarioTestCreated,
    ScenarioTestInformation,
    ScenarioTestMetadata,
)
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response, serve
from support import TOKEN, platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


TEST = sample("scenario", "ScenarioTest")
"""A scenario test with its runs, as the Rust SDK emits it."""
METADATA = sample("scenario", "ScenarioTestMetadata")
"""The metadata of a scenario test, as the Rust SDK emits it."""
INFORMATION = sample("scenario", "ScenarioTestInformation")
"""A scenario test, as an update returns it."""
RUN = TEST["runs"][0]
"""A run of the scenario test."""

WORKSPACE = "/v1/applications/routing"
EXPERIMENTS = f"{WORKSPACE}/experiments"
TESTS = f"{EXPERIMENTS}/batch"
WEATHER = f"{TESTS}/weather"

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that checks right away and often."""


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def instance(instance_id: str) -> dict[str, Any]:
    """Return an instance, as the platform returns it."""
    return {
        "id": instance_id,
        "application_id": "routing",
        "version_id": "v1",
        "name": instance_id,
        "description": "",
        "configuration": {"execution_class": "small"},
        "locked": False,
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
    }


def input_set() -> dict[str, Any]:
    """Return the input set `last-week`, of two run inputs, as the platform returns it."""
    return {
        "id": "last-week",
        "name": "Last week",
        "description": "",
        "app_id": "routing",
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
        "input_ids": ["run-1", "run-2"],
        "inputs": [],
    }


def managed_input_set(input_set_id: str, managed_input_ids: list[str]) -> dict[str, Any]:
    """Return an input set of the managed inputs `managed_input_ids`, as the platform returns it after creating it."""
    return {
        "id": input_set_id,
        "name": input_set_id,
        "description": "Automatically created from scenario test: weather",
        "app_id": "routing",
        "created_at": "2026-10-20T14:00:00Z",
        "updated_at": "2026-10-20T14:00:00Z",
        "input_ids": [],
        "inputs": [
            {"id": managed_input_id, "name": managed_input_id, "description": ""}
            for managed_input_id in managed_input_ids
        ],
    }


def managed_input(managed_input_id: str, upload_id: str) -> dict[str, Any]:
    """Return a managed input, as the platform returns it after creating it."""
    return {
        "id": managed_input_id,
        "name": managed_input_id,
        "description": "Automatically created from scenario test: weather",
        "app_id": "routing",
        "upload_id": upload_id,
        "format": {"input": {"type": "json"}, "output": {"type": "json"}},
        "created_at": "2026-10-20T14:00:00Z",
        "updated_at": "2026-10-20T14:00:00Z",
    }


def run(input_id: str, option_set: str, instance_id: str, input_set_id: str, repetition: int, number: int) -> Any:  # noqa: ANN401
    """Return a run of the batch body that `create_scenario` sends."""
    return {
        "input_id": input_id,
        "option_set": option_set,
        "instance_id": instance_id,
        "input_set_id": input_set_id,
        "scenario_id": option_set.rsplit("_", 1)[0],
        "repetition": repetition,
        "run_number": str(number),
    }


def on_input_set(instance_id: str, scenario_id: str | None = None, **fields: Any) -> Scenario:  # noqa: ANN401
    """Return a scenario of `instance_id` on the input set `last-week`."""
    return Scenario(
        scenario_id=scenario_id,
        instance_id=instance_id,
        scenario_input=ScenarioInput(scenario_input_type=ScenarioInputType.INPUT_SET, scenario_input_data="last-week"),
        **fields,
    )


def test_create_scenario_sends_every_parameter(server: MockServer) -> None:
    server.respond(
        Response.json(instance("production")),
        Response.json(input_set()),
        Response.json(instance("staging")),
        Response.json(input_set()),
        Response.json({"id": "weather"}, status=202),
    )
    rainy = on_input_set(
        "production",
        scenario_id="rainy",
        configuration=[
            ScenarioConfiguration(name="solve.duration", values=["5s", "10s"]),
            ScenarioConfiguration(name="solve.iterations", values=["10"]),
        ],
    )
    created = platform(server).create_scenario(
        workspace_id="routing",
        scenarios=[rainy, on_input_set("staging")],
        scenario_id="weather",
        name="Weather",
        description="Rain against sun.",
        repetitions=1,
    )

    assert created == ScenarioTestCreated(scenario_id="weather")
    assert calls(server) == [
        f"GET {WORKSPACE}/instances/production",
        f"GET {EXPERIMENTS}/inputsets/last-week",
        f"GET {WORKSPACE}/instances/staging",
        f"GET {EXPERIMENTS}/inputsets/last-week",
        f"POST {TESTS}",
    ]
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in server.requests)
    assert server.requests[4].json() == {
        "id": "weather",
        "name": "Weather",
        "description": "Rain against sun.",
        "type": "scenario",
        "option_sets": {
            "rainy_0": {"solve.duration": "5s", "solve.iterations": "10"},
            "rainy_1": {"solve.duration": "10s", "solve.iterations": "10"},
            "scenario-2_0": {},
        },
        "runs": [
            run("run-1", "rainy_0", "production", "last-week", 0, 1),
            run("run-1", "rainy_0", "production", "last-week", 1, 2),
            run("run-2", "rainy_0", "production", "last-week", 0, 3),
            run("run-2", "rainy_0", "production", "last-week", 1, 4),
            run("run-1", "rainy_1", "production", "last-week", 0, 5),
            run("run-1", "rainy_1", "production", "last-week", 1, 6),
            run("run-2", "rainy_1", "production", "last-week", 0, 7),
            run("run-2", "rainy_1", "production", "last-week", 1, 8),
            run("run-1", "scenario-2_0", "staging", "last-week", 0, 9),
            run("run-1", "scenario-2_0", "staging", "last-week", 1, 10),
            run("run-2", "scenario-2_0", "staging", "last-week", 0, 11),
            run("run-2", "scenario-2_0", "staging", "last-week", 1, 12),
        ],
    }


def test_create_scenario_makes_an_input_set_of_managed_inputs(server: MockServer) -> None:
    server.respond(
        Response.json(instance("production")),
        Response.json(managed_input_set("inpset-rainy-a1b2c3d4", ["monday", "tuesday"])),
        Response.json({"id": "weather"}, status=202),
    )
    rainy = Scenario(
        scenario_id="rainy",
        instance_id="production",
        scenario_input=ScenarioInput(
            scenario_input_type=ScenarioInputType.INPUT, scenario_input_data=["monday", "tuesday"]
        ),
    )
    platform(server).create_scenario(workspace_id="routing", scenarios=[rainy], scenario_id="weather")

    assert calls(server) == [
        f"GET {WORKSPACE}/instances/production",
        f"POST {EXPERIMENTS}/inputsets",
        f"POST {TESTS}",
    ]
    created_set = server.requests[1].json()
    assert created_set["id"].startswith("inpset-rainy-")
    assert created_set["description"] == "Automatically created from scenario test: weather"
    assert created_set["maximum_runs"] == 20
    assert created_set["inputs"] == [{"id": "monday"}, {"id": "tuesday"}]
    batch = server.requests[2].json()
    assert batch["option_sets"] == {"rainy_0": {}}
    assert batch["runs"] == [
        run("monday", "rainy_0", "production", "inpset-rainy-a1b2c3d4", 0, 1),
        run("tuesday", "rainy_0", "production", "inpset-rainy-a1b2c3d4", 0, 2),
    ]


def test_create_scenario_uploads_new_data_as_managed_inputs(server: MockServer) -> None:
    with serve() as bucket:
        bucket.respond(Response(200), Response(200))
        server.respond(
            Response.json(instance("production")),
            Response.json({"upload_id": "upload-1", "upload_url": f"{bucket.url}/uploads/upload-1"}),
            Response.json(managed_input("man-input-rainy-aaaaaaaa", "upload-1")),
            Response.json({"upload_id": "upload-2", "upload_url": f"{bucket.url}/uploads/upload-2"}),
            Response.json(managed_input("man-input-rainy-bbbbbbbb", "upload-2")),
            Response.json(
                managed_input_set("inpset-rainy-cccccccc", ["man-input-rainy-aaaaaaaa", "man-input-rainy-bbbbbbbb"])
            ),
            Response.json({"id": "weather"}, status=202),
        )
        rainy = Scenario(
            scenario_id="rainy",
            instance_id="production",
            scenario_input=ScenarioInput(
                scenario_input_type=ScenarioInputType.NEW,
                scenario_input_data=[{"stops": ["A"]}, {"stops": ["B", "C"]}],
            ),
        )
        platform(server).create_scenario(workspace_id="routing", scenarios=[rainy], scenario_id="weather")

        assert [f"{request.method} {request.path}" for request in bucket.requests] == [
            "PUT /uploads/upload-1",
            "PUT /uploads/upload-2",
        ]
        assert [request.body for request in bucket.requests] == [b'{"stops":["A"]}', b'{"stops":["B","C"]}']

    assert calls(server) == [
        f"GET {WORKSPACE}/instances/production",
        f"POST {WORKSPACE}/runs/uploadurl",
        f"POST {WORKSPACE}/inputs",
        f"POST {WORKSPACE}/runs/uploadurl",
        f"POST {WORKSPACE}/inputs",
        f"POST {EXPERIMENTS}/inputsets",
        f"POST {TESTS}",
    ]
    assert [server.requests[index].json()["upload_id"] for index in (2, 4)] == ["upload-1", "upload-2"]
    assert [item["id"] for item in server.requests[5].json()["inputs"]] == [
        "man-input-rainy-aaaaaaaa",
        "man-input-rainy-bbbbbbbb",
    ]
    assert [item["input_id"] for item in server.requests[6].json()["runs"]] == [
        "man-input-rainy-aaaaaaaa",
        "man-input-rainy-bbbbbbbb",
    ]


def test_create_scenario_with_the_defaults(server: MockServer) -> None:
    server.respond(
        Response.json(instance("production")),
        Response.json(input_set()),
        Response.json({"id": "scenario-x"}, status=202),
    )
    created = platform(server).create_scenario(workspace_id="routing", scenarios=[on_input_set("production")])

    # The ID is the one the platform answers with.
    assert created.scenario_id == "scenario-x"
    batch = server.requests[2].json()
    assert batch["id"].startswith("scenario-")
    assert batch["name"] == batch["id"]
    assert "description" not in batch
    assert [item["repetition"] for item in batch["runs"]] == [0, 0]


@pytest.mark.parametrize(
    ("scenarios", "repetitions", "reason"),
    [
        ([], None, "`scenarios` needs at least one scenario"),
        ([on_input_set("production")], 1000, "`repetitions` must be at most 999"),
        ([on_input_set("")], None, "needs an instance ID"),
        ([on_input_set("production", "rainy"), on_input_set("staging", "rainy")], None, "more than one scenario"),
        (
            [
                Scenario(
                    instance_id="production",
                    scenario_input=ScenarioInput(
                        scenario_input_type=ScenarioInputType.INPUT_SET, scenario_input_data=None
                    ),
                )
            ],
            None,
            "must be the ID of an input set",
        ),
        (
            [on_input_set("production", configuration=[ScenarioConfiguration(name="solve.duration", values=[])])],
            None,
            "needs at least one value",
        ),
    ],
    ids=["no-scenarios", "too-many-repetitions", "no-instance", "same-id", "no-input-data", "option-without-values"],
)
def test_create_scenario_rejects_a_test_that_cannot_run_before_any_request(
    server: MockServer, scenarios: list[Scenario], repetitions: int | None, reason: str
) -> None:
    with pytest.raises(InvalidError, match=reason):
        platform(server).create_scenario(workspace_id="routing", scenarios=scenarios, repetitions=repetitions)
    assert server.requests == []


def test_get_scenario_reads_every_page_of_its_runs(server: MockServer) -> None:
    second = {**RUN, "id": "run-b", "repetition": 1}
    third = {**RUN, "id": "run-c", "option_set": "rainy_1"}
    without_runs = {key: value for key, value in TEST.items() if key != "runs"}
    server.respond(
        Response.json(without_runs),
        Response.json({"runs": [RUN, second], "next_page_token": "page-2"}),
        Response.json({"runs": [third]}),
    )
    test = platform(server).get_scenario(workspace_id="routing", scenario_id="weather")

    assert calls(server) == [f"GET {WEATHER}", f"GET {WEATHER}/runs", f"GET {WEATHER}/runs"]
    assert server.requests[1].query == {"pagereturn": ["true"]}
    assert server.requests[2].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert test == ScenarioTest.from_dict({**TEST, "runs": [RUN, second, third]})
    assert test.status is ExperimentStatus.COMPLETED
    assert test.created_at == datetime(2026, 10, 20, 14, 0, 0, 123456, tzinfo=UTC)
    assert test.instance_ids == ["production", "staging"]
    assert test.option_sets == {"rainy_0": {"solve.duration": "5s"}, "rainy_1": {"solve.duration": "10s"}}
    assert test.experiment_type == "scenario"
    assert test.runs is not None
    assert all(isinstance(item, Run) for item in test.runs)
    assert [item.id for item in test.runs] == ["run-a", "run-b", "run-c"]


def test_get_scenario_polls_the_metadata_until_the_test_completes(server: MockServer) -> None:
    server.respond(
        Response.json({**METADATA, "status": "started"}),
        Response.json({**METADATA, "status": "stopping"}),
        Response.json({**METADATA, "status": "completed"}),
        Response.json(TEST),
        Response.json({"runs": [RUN]}),
    )
    test = platform(server).get_scenario(workspace_id="routing", scenario_id="weather", polling=FAST)

    assert calls(server) == [
        f"GET {WEATHER}/metadata",
        f"GET {WEATHER}/metadata",
        f"GET {WEATHER}/metadata",
        f"GET {WEATHER}",
        f"GET {WEATHER}/runs",
    ]
    assert test.status is ExperimentStatus.COMPLETED


def test_get_scenario_stops_polling_after_max_tries(server: MockServer) -> None:
    server.default(Response.json({**METADATA, "status": "started"}))
    polling = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=2)
    with pytest.raises(WaitError):
        platform(server).get_scenario(workspace_id="routing", scenario_id="weather", polling=polling)
    assert calls(server) == [f"GET {WEATHER}/metadata", f"GET {WEATHER}/metadata"]


def test_list_scenarios_reads_every_page(server: MockServer) -> None:
    listed = json.loads((SAMPLES / "scenario.json").read_text(encoding="utf-8"))["ScenarioTestMetadata"][1]
    other = {**listed, "id": "sunny", "status": "draft"}
    server.respond(
        Response.json({"items": [listed], "next_page_token": "page-2"}),
        Response.json({"items": [other]}),
    )
    tests = platform(server).list_scenarios(workspace_id="routing")

    assert calls(server) == [f"GET {TESTS}", f"GET {TESTS}"]
    assert server.requests[0].query == {"type": ["scenario"], "pagereturn": ["true"]}
    assert server.requests[1].query == {"type": ["scenario"], "pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert tests[0] == ScenarioTestMetadata.from_dict(listed)
    assert tests[0].option_sets == {"rainy_0": {"solve.duration": "5s"}}
    assert tests[0].instance_ids == ["production"]
    assert tests[0].input_set_id == ""
    assert tests[1].scenario_id == "sunny"
    assert tests[1].status is ExperimentStatus.DRAFT


def test_list_scenarios_reads_an_unknown_status_as_unknown(server: MockServer) -> None:
    server.respond(Response.json({"items": [{**METADATA, "status": "paused"}]}))
    [test] = platform(server).list_scenarios(workspace_id="routing")
    assert test.status is ExperimentStatus.UNKNOWN


def test_get_scenario_metadata(server: MockServer) -> None:
    server.respond(Response.json(METADATA))
    metadata = platform(server).get_scenario_metadata(workspace_id="routing", scenario_id="weather")

    assert calls(server) == [f"GET {WEATHER}/metadata"]
    assert metadata == ScenarioTestMetadata.from_dict(METADATA)
    assert metadata.workspace_id == "routing"
    assert metadata.status is ExperimentStatus.STARTED
    assert metadata.number_of_completed_runs == 1
    assert metadata.updated_at == datetime(2026, 10, 20, 14, 5, tzinfo=UTC)


def test_get_scenario_metadata_raises_the_status_of_a_missing_test(server: MockServer) -> None:
    server.respond(Response(404, b"batch experiment not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).get_scenario_metadata(workspace_id="routing", scenario_id="missing")
    assert caught.value.status == 404


def test_update_scenario_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(INFORMATION))
    updated = platform(server).update_scenario(
        workspace_id="routing",
        scenario_id="weather",
        name="Weather",
        description="Rain against sun, again.",
    )

    assert calls(server) == [f"PATCH {WEATHER}"]
    assert server.requests[0].json() == {"name": "Weather", "description": "Rain against sun, again."}
    assert updated == ScenarioTestInformation.from_dict(INFORMATION)
    assert updated.status is None


def test_update_scenario_sends_only_the_fields_set(server: MockServer) -> None:
    server.respond(Response.json(INFORMATION))
    platform(server).update_scenario(workspace_id="routing", scenario_id="weather", description="")
    assert server.requests[0].json() == {"description": ""}


def test_update_scenario_needs_a_field(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_scenario(workspace_id="routing", scenario_id="weather")
    assert server.requests == []


def test_delete_scenario(server: MockServer) -> None:
    server.respond(Response(204))
    platform(server).delete_scenario(workspace_id="routing", scenario_id="weather")
    assert calls(server) == [f"DELETE {WEATHER}"]


def test_delete_scenario_polls_until_the_test_is_gone(server: MockServer) -> None:
    server.respond(Response(204), Response.json({**TEST, "status": "started"}), Response(404, b"not found"))
    platform(server).delete_scenario(workspace_id="routing", scenario_id="weather", polling=FAST)
    assert calls(server) == [f"DELETE {WEATHER}", f"GET {WEATHER}", f"GET {WEATHER}"]


def test_delete_scenario_raises_when_the_platform_could_not_delete_the_test(server: MockServer) -> None:
    server.respond(Response(204), Response.json({**TEST, "status": "delete-failed"}))
    with pytest.raises(WaitError, match="could not delete the scenario test"):
        platform(server).delete_scenario(workspace_id="routing", scenario_id="weather", polling=FAST)


def test_scenario_input_writes_its_data_when_it_is_none() -> None:
    scenario_input = ScenarioInput(scenario_input_type=ScenarioInputType.INPUT_SET, scenario_input_data=None)
    assert scenario_input.to_dict() == {"scenario_input_type": "input_set", "scenario_input_data": None}
    assert scenario_input.to_dict() == json.loads(scenario_input.to_json())


def test_scenario_input_type_refuses_unknown_values() -> None:
    with pytest.raises(ValueError, match="'reused'"):
        ScenarioInputType("reused")


@pytest.mark.parametrize(
    "model",
    [
        ScenarioTest,
        ScenarioTestMetadata,
        ScenarioTestInformation,
        ScenarioTestCreated,
        ScenarioConfiguration,
        ScenarioInput,
        Scenario,
    ],
)
def test_samples_round_trip_through_the_models(model: type[FicoModel]) -> None:
    data = sample("scenario", model.__name__)
    assert model.from_dict(data).to_dict() == data
