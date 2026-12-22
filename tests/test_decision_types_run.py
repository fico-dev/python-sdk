"""The run models: how they read and write the Rust SDK's JSON, beyond what the drift tests compare."""

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import TypeAdapter, ValidationError

from fico_sdk._convert import _json, _parse
from fico_sdk.decision import (
    ContentFormat,
    Format,
    FormatInput,
    Metadata,
    MetricsIndicator,
    Run,
    RunAlreadySynced,
    RunAssetVisual,
    RunConfiguration,
    RunCreated,
    RunInformation,
    RunQueuing,
    RunResult,
    RunSkipped,
    RunStatus,
    RunSynced,
    RunSyncResult,
    RunType,
    RunTypeConfiguration,
    TrackedRun,
    TrackedRunStatus,
    WorkspaceSynced,
)


def metadata(**changes: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a run's metadata as the API sends it, with `changes`."""
    return {
        "application_id": "routing",
        "application_instance_id": "production",
        "application_version_id": "v1",
        "created_at": "2026-10-07T14:19:02Z",
        "duration": 5021,
        "error": "",
        "format": {"input": {"type": "json"}},
        "input_size": 1024,
        "output_size": 2048,
        "status_v2": "succeeded",
        **changes,
    }


def information(**changes: Any) -> dict[str, Any]:  # noqa: ANN401
    """Return a run's information as the API sends it, with `changes`."""
    return {"id": "run-1", "name": "Monday", "description": "", "user_email": "", "metadata": metadata(), **changes}


def test_run_statuses_are_terminal_as_in_rust() -> None:
    terminal = {status for status in RunStatus if status.is_terminal()}
    assert terminal == {RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELED}


def test_values_the_sdk_does_not_know_read_as_unknown() -> None:
    read = Metadata.model_validate_json(
        Metadata.model_validate(metadata())
        .to_json()
        .replace('"succeeded"', '"paused"')
        .replace('"json"', '"csv-archive"')
    )
    assert read.status is RunStatus.UNKNOWN
    assert not read.status.is_terminal()
    assert read.format.format_input.input_type is ContentFormat.UNKNOWN
    assert RunTypeConfiguration.model_validate({"type": "pipeline"}).run_type is RunType.UNKNOWN
    assert read.to_dict()["status_v2"] == "unknown"


def test_values_that_are_not_strings_are_refused_not_read_as_unknown() -> None:
    for value in (None, 5):
        with pytest.raises(ValueError):
            RunStatus(cast("str", value))
        with pytest.raises(ValidationError):
            FormatInput.model_validate({"type": value})


def test_tracked_run_statuses_have_no_unknown_value() -> None:
    with pytest.raises(ValidationError):
        TrackedRun.model_validate({"status": "paused"})


def test_models_read_wire_and_attribute_names_and_write_wire_names() -> None:
    by_wire = Metadata.model_validate(metadata(legacy="ignored", status="running"))
    by_name = Metadata(
        workspace_id="routing",
        environment_id="production",
        build_id="v1",
        created_at=datetime(2026, 10, 7, 14, 19, 2, tzinfo=UTC),
        duration=5021,
        error="",
        format=Format(format_input=FormatInput()),
        input_size=1024,
        output_size=2048,
        status=RunStatus.SUCCEEDED,
    )
    assert by_wire == by_name
    assert by_name.to_dict() == metadata(
        duration=5021.0, input_size=1024.0, output_size=2048.0, created_at="2026-10-07T14:19:02Z"
    )


def test_timestamps_are_datetimes() -> None:
    read = Metadata.model_validate(metadata(created_at="2026-10-07T14:19:02.123456789Z"))
    assert read.created_at == datetime(2026, 10, 7, 14, 19, 2, 123456, tzinfo=UTC)
    assert read.to_dict()["created_at"] == "2026-10-07T14:19:02.123456Z"


def test_an_empty_run_type_reads_as_unset() -> None:
    run_type = RunTypeConfiguration.model_validate({"type": "", "definition_id": ""})
    assert run_type.run_type is None
    assert run_type.to_dict() == {"definition_id": ""}


def test_a_run_result_has_its_information_flattened() -> None:
    wire = information(output={"value": 42, "note": None}, error_log={"stderr": "solving"})
    result = _parse(RunResult, _json(wire) or b"")
    assert isinstance(result, RunInformation)
    assert result.metadata.status is RunStatus.SUCCEEDED
    assert result.output == {"value": 42, "note": None}
    assert result.error_log is not None and result.error_log.stderr == "solving"
    emitted = result.to_dict()
    assert emitted["id"] == "run-1"
    assert emitted["output"] == {"value": 42, "note": None}
    assert emitted["console_url"] == ""


def test_workspace_registered_is_left_out_when_false() -> None:
    assert RunCreated(run_id="run-1").to_dict() == {"run_id": "run-1"}
    assert RunCreated(run_id="local-1", workspace_registered=True).to_json() == (
        '{"run_id":"local-1","workspace_registered":true}'
    )
    assert WorkspaceSynced(runs=[]).to_dict() == {"runs": []}


def test_sync_results_are_told_apart_by_outcome() -> None:
    record = {"run_id": "run-9", "synced_at": "2026-10-08T09:00:00Z", "app_id": "routing"}
    synced = WorkspaceSynced.model_validate(
        {
            "runs": [
                {"run_id": "local-1", "outcome": "synced", "synced_run": record},
                {"run_id": "local-2", "outcome": "already_synced", "synced_run": record},
                {"run_id": "local-3", "outcome": "skipped", "reason": "it is running"},
            ]
        }
    )
    assert [type(run) for run in synced.runs] == [RunSynced, RunAlreadySynced, RunSkipped]
    skipped = synced.runs[2]
    assert isinstance(skipped, RunSkipped) and skipped.reason == "it is running"
    assert synced.runs[0].run_id == "local-1"
    with pytest.raises(ValidationError):
        TypeAdapter(RunSyncResult).validate_python({"run_id": "local-4", "outcome": "paused"})


def test_a_metric_writes_its_value_when_it_is_null() -> None:
    assert MetricsIndicator(name="optimal", value=None).to_dict() == {"name": "optimal", "value": None}
    assert MetricsIndicator(name="cost", value=12.5).to_json() == '{"name":"cost","value":12.5}'


def test_a_metric_selected_by_include_keeps_its_value() -> None:
    metric = MetricsIndicator(name="cost", value=12.5)
    assert metric.model_dump(include={"name"}) == {"name": "cost"}
    assert metric.model_dump(include={"name", "value"}) == {"name": "cost", "value": 12.5}
    null = MetricsIndicator(name="optimal", value=None)
    assert null.model_dump(include={"name"}) == {"name": "optimal"}
    assert null.model_dump(exclude={"value"}) == {"name": "optimal"}
    assert null.model_dump(include={"name", "value"}, exclude_none=True) == {"name": "optimal", "value": None}


def test_a_visual_reads_its_schema() -> None:
    visual = RunAssetVisual.model_validate({"schema": "geojson", "type": "custom-tab", "label": "Map"})
    assert visual.visual_schema == "geojson"
    assert visual.visual_type == "custom-tab"
    assert visual.to_dict() == {"schema": "geojson", "type": "custom-tab", "label": "Map"}


def test_responses_are_frozen_and_inputs_are_not() -> None:
    run = Run.model_validate(
        {
            "id": "run-1",
            "user_email": "",
            "name": "",
            "description": "",
            "created_at": "2026-10-07T14:19:02Z",
            "application_id": "routing",
            "application_instance_id": "production",
            "application_version_id": "v1",
            "run_type": {},
            "execution_class": "",
            "runtime": "",
            "status_v2": "queued",
        }
    )
    with pytest.raises(ValidationError):
        run.name = "renamed"
    configuration = RunConfiguration()
    configuration.queuing = RunQueuing(priority=1)
    configuration.format = Format(format_input=FormatInput(input_type=ContentFormat.MULTI_FILE))
    assert configuration.to_dict() == {"format": {"input": {"type": "multi-file"}}, "queuing": {"priority": 1}}


def test_unsigned_fields_refuse_negative_numbers() -> None:
    with pytest.raises(ValidationError):
        RunQueuing(priority=-1)


def test_a_tracked_run_takes_paths() -> None:
    run = TrackedRun(status=TrackedRunStatus.FAILED, input_file=Path("input.json"), logs="infeasible")
    assert run.to_dict() == {"status": "failed", "input_file": "input.json", "logs": "infeasible"}
