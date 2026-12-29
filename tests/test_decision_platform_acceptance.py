import copy
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    AcceptanceResultsStatus,
    AcceptanceTest,
    Comparison,
    DistributionSummaryStatistics,
    ExperimentStatus,
    Metric,
    MetricToleranceType,
    MetricType,
    PollingOptions,
    StatisticType,
)
from fico_sdk.errors import InvalidError, StatusError, WaitError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def samples(rust_file: str, type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`, of `rust_file`."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name]
    return values


ACCEPTANCE, CREATED, UPDATED = samples("acceptance", "AcceptanceTest")
"""A completed acceptance test with its results and runs, as the Rust SDK emits it; one as the platform's create returns
it, with an empty `results_status`; and one as its update returns it."""

METRIC = samples("acceptance", "Metric")[0]
"""A metric, as the Rust SDK emits it."""

GOT = {key: value for key, value in ACCEPTANCE.items() if key != "runs"}
"""The completed acceptance test, as the platform's get returns it: without its runs."""

RUNS = {"runs": ACCEPTANCE["runs"]}
"""The page of the runs of the completed acceptance test's batch experiment."""

STARTED = {key: value for key, value in GOT.items() if key not in ("results", "results_status")} | {"status": "started"}
"""The acceptance test, as the platform's get returns it while it runs."""

INPUT_SET = {
    "id": "last-week",
    "name": "Last week",
    "description": "Runs of the production instance.",
    "app_id": "routing",
    "created_at": "2026-10-01T12:00:00Z",
    "input_ids": ["run-1", "run-2"],
    "updated_at": "2026-10-01T12:00:00Z",
    "inputs": [],
}
"""An input set of run inputs, as the platform returns it."""

EXPERIMENTS = "/v1/applications/routing/experiments"
TESTS = f"{EXPERIMENTS}/acceptance"

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)

REQUIRED: dict[str, Any] = {
    "workspace_id": "routing",
    "baseline_instance_id": "production",
    "candidate_instance_id": "candidate",
    "input_set_id": "last-week",
}
"""The required arguments of `create_acceptance`, but `metrics`."""


def metric() -> Metric:
    return Metric.from_dict(METRIC)


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_acceptance_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(INPUT_SET), Response.json({"id": "acceptance-1"}), Response.json(CREATED))
    test = platform(server).create_acceptance(
        workspace_id="routing",
        baseline_instance_id="production",
        candidate_instance_id="candidate",
        input_set_id="last-week",
        metrics=[metric()],
        acceptance_id="acceptance-1",
        name="Version 2",
        description="Candidate against production.",
    )

    assert calls(server) == [
        f"GET {EXPERIMENTS}/inputsets/last-week",
        f"POST {EXPERIMENTS}/batch",
        f"POST {TESTS}",
    ]

    def run(input_id: str, instance_id: str) -> dict[str, str]:
        return {"input_id": input_id, "instance_id": instance_id, "input_set_id": "last-week"}

    assert server.requests[1].json() == {
        "id": "acceptance-1",
        "name": "Version 2",
        "description": "Candidate against production.",
        "type": "batch",
        "runs": [
            run("run-1", "candidate"),
            run("run-2", "candidate"),
            run("run-1", "production"),
            run("run-2", "production"),
        ],
    }
    assert server.requests[2].json() == {
        "id": "acceptance-1",
        "name": "Version 2",
        "description": "Candidate against production.",
        "experiment_id": "acceptance-1",
        "control": {"instance_id": "production"},
        "candidate": {"instance_id": "candidate"},
        "metrics": [METRIC],
    }
    assert test == AcceptanceTest.from_dict(CREATED)
    assert test.acceptance_id == "acceptance-1"
    assert test.workspace_id == "routing"
    assert test.control is not None
    assert (test.control.instance_id, test.control.build_id) == ("production", "v1")
    assert test.candidate is not None
    assert test.candidate.instance_id == "candidate"
    assert test.metrics == [metric()]
    assert (test.status, test.results_status, test.results, test.runs) == (None, None, None, None)


def test_create_acceptance_with_the_defaults(server: MockServer) -> None:
    # The mock can't echo the generated ID, so the create stops at the Rust SDK's check of the batch's ID.
    server.respond(Response.json(INPUT_SET), Response.json({"id": "placeholder"}))
    with pytest.raises(InvalidError, match="batch experiment as `placeholder`"):
        platform(server).create_acceptance(**REQUIRED, metrics=[metric()])

    assert calls(server) == [f"GET {EXPERIMENTS}/inputsets/last-week", f"POST {EXPERIMENTS}/batch"]
    batch = server.requests[1].json()
    assert re.fullmatch(r"acceptance-\w{8}", batch["id"]), batch["id"]
    assert batch["name"] == batch["id"]
    assert "description" not in batch


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"input_set_id": ""}, "`input_set_id` must be set"),
        ({"baseline_instance_id": ""}, "`baseline_instance_id` must be set"),
        ({"candidate_instance_id": ""}, "`candidate_instance_id` must be set"),
        ({"metrics": []}, "`metrics` needs at least one metric"),
    ],
)
def test_create_acceptance_rejects_a_missing_field_before_any_request(
    server: MockServer, change: dict[str, Any], message: str
) -> None:
    arguments = {**REQUIRED, "metrics": [metric()], **change}
    with pytest.raises(InvalidError, match=re.escape(message)):
        platform(server).create_acceptance(**arguments)
    assert server.requests == []


@pytest.mark.parametrize(
    ("path", "value", "name"),
    [
        (("field",), "", "field"),
        (("metric_type",), MetricType.UNKNOWN, "metric_type"),
        (("statistic",), StatisticType.UNKNOWN, "statistic"),
        (("params", "operator"), Comparison.UNKNOWN, "params.operator"),
        (("params", "tolerance", "tolerance_type"), MetricToleranceType.UNKNOWN, "params.tolerance.type"),
    ],
)
def test_create_acceptance_rejects_unknown_metric_values_before_any_request(
    server: MockServer, path: tuple[str, ...], value: object, name: str
) -> None:
    changed = metric()
    owner: Any = changed
    for attribute in path[:-1]:
        owner = getattr(owner, attribute)
    setattr(owner, path[-1], value)

    with pytest.raises(InvalidError, match=re.escape(f"`metrics[0].{name}` must be set to a known value")):
        platform(server).create_acceptance(**REQUIRED, metrics=[changed])
    assert server.requests == []


def test_get_acceptance(server: MockServer) -> None:
    server.respond(Response.json(GOT), Response.json(RUNS))
    test = platform(server).get_acceptance(workspace_id="routing", acceptance_id="acceptance-1")

    assert calls(server) == [f"GET {TESTS}/acceptance-1", f"GET {EXPERIMENTS}/batch/acceptance-1/runs"]
    assert server.requests[1].query == {"pagereturn": ["true"]}
    assert test.status is ExperimentStatus.COMPLETED
    assert test.results_status is AcceptanceResultsStatus.SUCCEEDED
    assert test.created_at == datetime(2026, 10, 20, 14, tzinfo=UTC)
    assert test.runs is not None
    assert [run.id for run in test.runs] == ["candidate-run-1"]
    assert test.runs[0].instance_id == "candidate"

    assert test.results is not None
    assert test.results.passed is True
    assert test.results.error is None
    assert test.results.metric_results is not None
    (result,) = test.results.metric_results
    assert result.passed is True
    assert result.metric == metric()
    control = result.statistics.control
    assert (control.instance_id, control.build_id, control.number_of_runs_total) == ("production", "v1", 2)
    assert control.distribution_summary_statistics.mean == 11.0
    assert control.distribution_percentiles.p50 == 11.0
    candidate = result.statistics.candidate
    assert (candidate.instance_id, candidate.build_id) == ("candidate", "v2")
    assert math.isnan(candidate.distribution_summary_statistics.mean)
    assert result.metric_pairs == {"input-1": (10.0, 10.0), "input-2": (12.0, None)}
    # `nan` is not equal to itself, so the test is compared as the JSON it writes.
    assert test.to_dict() == ACCEPTANCE


def test_get_acceptance_polls_until_it_completes(server: MockServer) -> None:
    server.respond(
        Response.json(STARTED),
        Response.json(STARTED),
        Response.json(GOT),
        Response.json({"runs": []}),
    )
    test = platform(server).get_acceptance(workspace_id="routing", acceptance_id="acceptance-1", polling=FAST)

    assert calls(server) == [f"GET {TESTS}/acceptance-1"] * 3 + [f"GET {EXPERIMENTS}/batch/acceptance-1/runs"]
    assert test.status is ExperimentStatus.COMPLETED
    assert test.results is not None
    assert test.runs == []


def test_get_acceptance_stops_polling_after_max_tries(server: MockServer) -> None:
    server.default(Response.json(STARTED))
    polling = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=2)
    with pytest.raises(WaitError, match="no terminal state after 2 tries"):
        platform(server).get_acceptance(workspace_id="routing", acceptance_id="acceptance-1", polling=polling)
    assert len(server.requests) == 2


def test_get_acceptance_raises_the_status_of_a_missing_test(server: MockServer) -> None:
    server.respond(Response(404, b"acceptance test not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).get_acceptance(workspace_id="routing", acceptance_id="missing")
    assert caught.value.status == 404


def test_list_acceptances(server: MockServer) -> None:
    new = {**CREATED, "id": "acceptance-2", "results_status": "archived"}
    server.respond(Response.json({"items": [CREATED, new]}))
    tests = platform(server).list_acceptances(workspace_id="routing")

    assert calls(server) == [f"GET {TESTS}"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert [test.acceptance_id for test in tests] == ["acceptance-1", "acceptance-2"]
    assert tests[0] == AcceptanceTest.from_dict(CREATED)
    # The platform sends `""` for results it hasn't computed, and the Rust SDK reads a new status as unknown.
    assert tests[0].results_status is None
    assert tests[1].results_status is AcceptanceResultsStatus.UNKNOWN
    assert tests[0].runs is None


def test_list_acceptances_reads_unknown_metric_values(server: MockServer) -> None:
    new = copy.deepcopy(CREATED)
    new["metrics"] = [
        {
            "field": "result.value",
            "metric_type": "absolute-tolerance",
            "params": {"operator": "approx", "tolerance": {"type": "percent", "value": 1}},
            "statistic": "p999",
        }
    ]
    server.respond(Response.json({"items": [new]}))
    (test,) = platform(server).list_acceptances(workspace_id="routing")

    assert test.metrics is not None
    (read,) = test.metrics
    assert read.metric_type is MetricType.UNKNOWN
    assert read.params.operator is Comparison.UNKNOWN
    assert read.params.tolerance.tolerance_type is MetricToleranceType.UNKNOWN
    assert read.statistic is StatisticType.UNKNOWN


def test_update_acceptance_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(UPDATED))
    test = platform(server).update_acceptance(
        workspace_id="routing",
        acceptance_id="acceptance-1",
        name="Version 2",
        description="Version 2 against production.",
    )

    assert calls(server) == [f"PATCH {TESTS}/acceptance-1"]
    assert server.requests[0].json() == {"name": "Version 2", "description": "Version 2 against production."}
    assert test == AcceptanceTest.from_dict(UPDATED)
    assert test.description == "Version 2 against production."
    assert test.updated_at == datetime(2026, 10, 20, 15, tzinfo=UTC)
    assert test.metrics is None


def test_update_acceptance_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(UPDATED))
    platform(server).update_acceptance(
        workspace_id="routing", acceptance_id="acceptance-1", description="Version 2 against production."
    )
    assert server.requests[0].json() == {"description": "Version 2 against production."}


@pytest.mark.parametrize("change", [{}, {"name": "", "description": ""}])
def test_update_acceptance_needs_a_change(server: MockServer, change: dict[str, str]) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_acceptance(workspace_id="routing", acceptance_id="acceptance-1", **change)
    assert server.requests == []


def test_delete_acceptance_sends_every_parameter(server: MockServer) -> None:
    server.respond(
        Response.json({"items": [CREATED]}),
        Response(204),
        Response(204),
        Response.json({"id": "acceptance-1", "status": "deleting"}),
        Response(404, b"batch experiment not found"),
    )
    platform(server).delete_acceptance(workspace_id="routing", acceptance_id="acceptance-1", polling=FAST)

    batch = f"{EXPERIMENTS}/batch/acceptance-1"
    assert calls(server) == [
        f"GET {TESTS}",
        f"DELETE {TESTS}/acceptance-1",
        f"DELETE {batch}",
        f"GET {batch}",
        f"GET {batch}",
    ]


def test_delete_acceptance_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json({"items": [CREATED]}), Response(204), Response(204))
    assert platform(server).delete_acceptance(workspace_id="routing", acceptance_id="acceptance-1") is None  # type: ignore[func-returns-value]
    assert calls(server) == [f"GET {TESTS}", f"DELETE {TESTS}/acceptance-1", f"DELETE {EXPERIMENTS}/batch/acceptance-1"]


def test_delete_acceptance_raises_the_status_of_a_missing_test(server: MockServer) -> None:
    server.respond(Response.json({"items": [CREATED]}), Response(404, b"acceptance test not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).delete_acceptance(workspace_id="routing", acceptance_id="acceptance-9")
    assert caught.value.status == 404
    assert len(server.requests) == 2


def test_delete_acceptance_ends_the_polling_of_a_failed_batch_delete(server: MockServer) -> None:
    server.respond(
        Response.json({"items": [CREATED]}),
        Response(204),
        Response(204),
        Response.json({"id": "acceptance-1", "status": "delete-failed"}),
    )
    with pytest.raises(WaitError, match="could not delete the batch experiment"):
        platform(server).delete_acceptance(workspace_id="routing", acceptance_id="acceptance-1", polling=FAST)


def test_the_samples_round_trip_through_the_model() -> None:
    for sample in (ACCEPTANCE, UPDATED):
        test = AcceptanceTest.model_validate_json(json.dumps(sample))
        assert test.to_dict() == sample
        assert json.loads(test.to_json()) == sample
    # The Rust SDK reads an empty `results_status` as unset, and leaves it out.
    created = AcceptanceTest.from_dict(CREATED).to_dict()
    assert created == {key: value for key, value in CREATED.items() if key != "results_status"}


def test_statistics_read_and_write_values_that_are_not_finite() -> None:
    statistics = DistributionSummaryStatistics.from_dict(
        {
            "min": 10.0,
            "max": "+inf",
            "count": 2,
            "mean": "inf",
            "std": "nan",
            "shifted_geometric_mean": "-inf",
            "shift_parameter": 0.0,
        }
    )
    assert statistics.max == math.inf
    assert statistics.mean == math.inf
    assert math.isnan(statistics.std)
    assert statistics.shifted_geometric_mean == -math.inf

    written = statistics.to_dict()
    assert (written["min"], written["max"], written["mean"]) == (10.0, "+inf", "+inf")
    assert (written["std"], written["shifted_geometric_mean"]) == ("nan", "-inf")
    assert json.loads(statistics.to_json())["std"] == "nan"
    # In Python mode, the statistics stay numbers.
    assert math.isnan(statistics.model_dump()["std"])

    with pytest.raises(ValidationError):
        DistributionSummaryStatistics.from_dict({**written, "count": -1})


def test_metrics_are_mutable_and_read_attribute_and_wire_names() -> None:
    changed = metric()
    changed.statistic = StatisticType.P95
    changed.params.operator = Comparison.NOT_EQUAL_TO
    changed.params.tolerance.tolerance_type = MetricToleranceType.UNDEFINED
    changed.params.tolerance.value = 0
    assert changed.to_dict() == {
        "field": "result.value",
        "metric_type": "direct-comparison",
        "params": {"operator": "ne", "tolerance": {"type": "", "value": 0.0}},
        "statistic": "p95",
    }
    by_name = copy.deepcopy(METRIC)
    by_name["params"]["tolerance"] = {"tolerance_type": "relative", "value": 5.0}
    assert Metric.from_dict(by_name) == metric()


def test_an_acceptance_test_is_frozen() -> None:
    test = AcceptanceTest.from_dict(UPDATED)
    with pytest.raises(ValidationError):
        test.name = "Other"
