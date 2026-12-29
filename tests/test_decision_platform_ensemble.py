import copy
import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeVar

import pytest
from pydantic import BaseModel, ValidationError

from fico_sdk.decision import (
    EnsembleDefinition,
    EvaluationRule,
    RuleObjective,
    RuleTolerance,
    RuleToleranceType,
    RunGroup,
)
from fico_sdk.errors import InvalidError, StatusError
from mock_server import MockServer, Response
from support import platform

SAMPLES = Path(__file__).parent / "drift" / "samples"

T = TypeVar("T", bound=BaseModel)


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


ENSEMBLE = sample("ensemble", "EnsembleDefinition")
"""An ensemble definition, as the Rust SDK emits it."""


def run_groups() -> list[RunGroup]:
    return [
        RunGroup(group_id="quick", instance_id="quick-instance", options={"solve.duration": "5s"}),
        RunGroup(group_id="thorough", instance_id="thorough-instance", repetitions=2),
    ]


def rules() -> list[EvaluationRule]:
    return [
        EvaluationRule(
            rule_id="cost",
            metrics_path="$.result.value",
            objective=RuleObjective.MINIMIZE,
            tolerance=RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.RELATIVE),
            index=0,
        )
    ]


WIRE_RUN_GROUPS: list[dict[str, Any]] = [
    {"id": "quick", "instance_id": "quick-instance", "options": {"solve.duration": "5s"}},
    {"id": "thorough", "instance_id": "thorough-instance", "repetitions": 2},
]
"""The run groups of `run_groups()`, as a request carries them."""

WIRE_RULES: list[dict[str, Any]] = [
    {
        "id": "cost",
        "statistics_path": "$.result.value",
        "objective": "minimize",
        "tolerance": {"value": 0.05, "type": "relative"},
        "index": 0,
    }
]
"""The rules of `rules()`, as a request carries them."""

NOT_FOUND = Response(404, b"ensemble not found")


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def test_create_ensemble_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(ENSEMBLE))
    ensemble = platform(server).create_ensemble(
        workspace_id="routing",
        run_groups=run_groups(),
        rules=rules(),
        ensemble_id="fast-or-cheap",
        name="Fast or cheap",
        description="Picks the cheapest plan, then the fastest.",
    )

    assert calls(server) == ["POST /v1/applications/routing/ensembles"]
    assert server.requests[0].json() == {
        "id": "fast-or-cheap",
        "run_groups": WIRE_RUN_GROUPS,
        "rules": WIRE_RULES,
        "name": "Fast or cheap",
        "description": "Picks the cheapest plan, then the fastest.",
    }
    assert ensemble == EnsembleDefinition.from_dict(ENSEMBLE)


def test_create_ensemble_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json(ENSEMBLE))
    platform(server).create_ensemble(workspace_id="routing", run_groups=run_groups(), rules=rules())

    assert calls(server) == ["POST /v1/applications/routing/ensembles"]
    body = server.requests[0].json()
    assert re.fullmatch(r"ensemble-[a-z0-9]{8}", body["id"]), body["id"]
    assert body == {
        "id": body["id"],
        "run_groups": WIRE_RUN_GROUPS,
        "rules": WIRE_RULES,
        "name": body["id"],
        "description": body["id"],
    }


def test_create_ensemble_reads_empty_strings_as_unset(server: MockServer) -> None:
    server.respond(Response.json(ENSEMBLE), Response.json(ENSEMBLE))
    root = platform(server)
    root.create_ensemble(workspace_id="routing", run_groups=run_groups(), rules=rules(), ensemble_id="", name="")
    root.create_ensemble(
        workspace_id="routing",
        run_groups=run_groups(),
        rules=rules(),
        ensemble_id="fast-or-cheap",
        name="Fast or cheap",
        description="",
    )

    generated = server.requests[0].json()
    assert generated["id"].startswith("ensemble-")
    assert (generated["name"], generated["description"]) == (generated["id"], generated["id"])
    named = server.requests[1].json()
    assert (named["name"], named["description"]) == ("Fast or cheap", "Fast or cheap")


def _changed(items: list[T], position: int, **changes: object) -> list[T]:
    """Return a copy of `items` whose item at `position` has `changes`."""
    copied = copy.deepcopy(items)
    copied[position] = copied[position].model_copy(update=changes)
    return copied


@pytest.mark.parametrize(
    ("groups", "rule_list", "message"),
    [
        ([], rules(), "`run_groups` needs at least one run group"),
        (run_groups(), [], "`rules` needs at least one rule"),
        (_changed(run_groups(), 1, group_id=""), rules(), "`run_groups[1]` needs a `group_id` (`id`)"),
        (_changed(run_groups(), 0, instance_id=""), rules(), "`run_groups[0]` needs an `instance_id`"),
        (run_groups(), _changed(rules(), 0, rule_id=""), "`rules[0]` needs a `rule_id` (`id`)"),
        (run_groups(), _changed(rules(), 0, metrics_path=""), "`rules[0]` needs a `metrics_path` (`statistics_path`)"),
        (
            run_groups(),
            _changed(rules(), 0, objective=RuleObjective.UNKNOWN),
            "`rules[0].objective` must be `maximize` or `minimize`",
        ),
        (
            run_groups(),
            _changed(rules(), 0, tolerance=RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.UNKNOWN)),
            "`rules[0].tolerance.type` must be `absolute` or `relative`",
        ),
        (run_groups(), rules() + _changed(rules(), 0, index=1), "more than one rule has the ID `cost`"),
    ],
)
def test_create_ensemble_rejects_bad_run_groups_and_rules_before_any_request(
    server: MockServer, groups: list[RunGroup], rule_list: list[EvaluationRule], message: str
) -> None:
    with pytest.raises(InvalidError, match=re.escape(message)):
        platform(server).create_ensemble(workspace_id="routing", run_groups=groups, rules=rule_list)
    assert server.requests == []


def test_get_ensemble(server: MockServer) -> None:
    server.respond(Response.json({**ENSEMBLE, "unmodeled": {"kept": False}}))
    ensemble = platform(server).get_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap")

    assert calls(server) == ["GET /v1/applications/routing/ensembles/fast-or-cheap"]
    assert ensemble.ensemble_id == "fast-or-cheap"
    assert ensemble.workspace_id == "routing"
    assert ensemble.name == "Fast or cheap"
    assert ensemble.description == "Picks the cheapest plan, then the fastest."
    assert ensemble.created_at == datetime(2026, 10, 1, 12, 0, 0, 123456, tzinfo=UTC)
    assert ensemble.updated_at == datetime(2026, 10, 2, 8, 30, tzinfo=UTC)

    quick, thorough = ensemble.run_groups
    assert (quick.group_id, quick.instance_id) == ("quick", "quick-instance")
    assert quick.options == {"solve.duration": "5s"}
    assert quick.repetitions == 0
    assert (thorough.group_id, thorough.instance_id) == ("thorough", "thorough-instance")
    assert thorough.options is None
    assert thorough.repetitions == 2

    cost, duration = ensemble.rules
    assert cost.rule_id == "cost"
    assert cost.metrics_path == "$.result.value"
    assert cost.objective is RuleObjective.MINIMIZE
    assert cost.tolerance.value == 0.05
    assert cost.tolerance.tolerance_type is RuleToleranceType.RELATIVE
    assert cost.index == 0
    assert duration.tolerance.tolerance_type is RuleToleranceType.ABSOLUTE
    assert duration.index == 1
    assert ensemble.to_dict() == ENSEMBLE


def test_get_ensemble_reads_unknown_rule_values_and_a_minimal_ensemble(server: MockServer) -> None:
    unknown = copy.deepcopy(ENSEMBLE)
    unknown["rules"][0]["objective"] = "balance"
    unknown["rules"][0]["tolerance"]["type"] = "percentile"
    minimal = {key: value for key, value in ENSEMBLE.items() if key not in ("name", "description")}
    server.respond(Response.json(unknown), Response.json(minimal))
    root = platform(server)

    rule = root.get_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap").rules[0]
    assert rule.objective is RuleObjective.UNKNOWN
    assert rule.tolerance.tolerance_type is RuleToleranceType.UNKNOWN

    ensemble = root.get_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap")
    assert (ensemble.name, ensemble.description) == ("", "")


def test_get_ensemble_raises_the_status_of_a_missing_ensemble(server: MockServer) -> None:
    server.respond(NOT_FOUND)
    with pytest.raises(StatusError) as caught:
        platform(server).get_ensemble(workspace_id="routing", ensemble_id="missing")
    assert caught.value.status == 404


def test_get_ensemble_encodes_its_ids_in_the_path(server: MockServer) -> None:
    server.respond(Response.json(ENSEMBLE))
    platform(server).get_ensemble(workspace_id="my workspace", ensemble_id="fast?cheap")
    assert calls(server) == ["GET /v1/applications/my%20workspace/ensembles/fast%3Fcheap"]


def test_list_ensembles_reads_every_page(server: MockServer) -> None:
    second = {**ENSEMBLE, "id": "cheap-only"}
    server.respond(
        Response.json({"items": [ENSEMBLE], "next_page_token": "page-2"}),
        Response.json({"items": [second]}),
    )
    ensembles = platform(server).list_ensembles(workspace_id="routing")

    assert calls(server) == ["GET /v1/applications/routing/ensembles", "GET /v1/applications/routing/ensembles"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert server.requests[1].query == {"pagereturn": ["true"], "pagetoken": ["page-2"]}
    assert [ensemble.ensemble_id for ensemble in ensembles] == ["fast-or-cheap", "cheap-only"]
    assert ensembles[0] == EnsembleDefinition.from_dict(ENSEMBLE)


def test_update_ensemble_sends_every_parameter(server: MockServer) -> None:
    updated = {**ENSEMBLE, "name": "", "description": "Cheapest plan wins."}
    server.respond(Response.json(updated))
    ensemble = platform(server).update_ensemble(
        workspace_id="routing",
        ensemble_id="fast-or-cheap",
        name="",
        description="Cheapest plan wins.",
    )

    assert calls(server) == ["PATCH /v1/applications/routing/ensembles/fast-or-cheap"]
    assert server.requests[0].json() == {"name": "", "description": "Cheapest plan wins."}
    assert ensemble == EnsembleDefinition.from_dict(updated)


def test_update_ensemble_sends_only_the_fields_that_are_set(server: MockServer) -> None:
    server.respond(Response.json(ENSEMBLE))
    platform(server).update_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap", name="Fast or cheap")
    assert server.requests[0].json() == {"name": "Fast or cheap"}


def test_update_ensemble_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="an update needs `name` or `description`"):
        platform(server).update_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap")
    assert server.requests == []


def test_delete_ensemble(server: MockServer) -> None:
    server.respond(Response(204))
    root = platform(server)
    assert root.delete_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["DELETE /v1/applications/routing/ensembles/fast-or-cheap"]


def test_delete_ensemble_rejects_ids_that_leave_the_path_before_any_request(server: MockServer) -> None:
    root = platform(server)
    for workspace_id, ensemble_id in [("routing", ".."), ("..", "fast-or-cheap"), ("routing", ""), ("routing", "a/b")]:
        with pytest.raises(InvalidError):
            root.delete_ensemble(workspace_id=workspace_id, ensemble_id=ensemble_id)
    assert server.requests == []


def test_the_sample_round_trips_through_the_model() -> None:
    ensemble = EnsembleDefinition.model_validate_json(json.dumps(ENSEMBLE))
    assert ensemble.to_dict() == ENSEMBLE
    assert json.loads(ensemble.to_json()) == ENSEMBLE


def test_models_read_attribute_and_wire_names() -> None:
    by_name = EvaluationRule(
        rule_id="cost",
        metrics_path="$.result.value",
        objective=RuleObjective.MINIMIZE,
        tolerance=RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.RELATIVE),
        index=0,
    )
    assert by_name == EvaluationRule.from_dict(WIRE_RULES[0])
    assert by_name.to_dict() == WIRE_RULES[0]
    assert run_groups() == [RunGroup.from_dict(group) for group in WIRE_RUN_GROUPS]
    assert [group.to_dict() for group in run_groups()] == WIRE_RUN_GROUPS
    fields = {"run_groups": [], "rules": [], "created_at": "2026-10-01T12:00:00Z", "updated_at": "2026-10-01T12:00:00Z"}
    assert EnsembleDefinition.from_dict(
        {"ensemble_id": "fast-or-cheap", "workspace_id": "routing", **fields}
    ) == EnsembleDefinition.from_dict({"id": "fast-or-cheap", "application_id": "routing", **fields})


def test_a_definition_is_frozen_and_its_inputs_are_not() -> None:
    ensemble = EnsembleDefinition.from_dict(ENSEMBLE)
    with pytest.raises(ValidationError):
        ensemble.name = "Other"
    group = run_groups()[0]
    group.repetitions = 3
    rule = rules()[0]
    rule.tolerance.value = 0.1
    assert (group.repetitions, rule.tolerance.value) == (3, 0.1)


def test_unsigned_fields_refuse_negative_values() -> None:
    with pytest.raises(ValidationError):
        RunGroup(group_id="quick", instance_id="quick-instance", repetitions=-1)
    with pytest.raises(ValidationError):
        EvaluationRule.from_dict({**WIRE_RULES[0], "index": -1})
