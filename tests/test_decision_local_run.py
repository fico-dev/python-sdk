import json
import os
import sys
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from fico_sdk import _core
from fico_sdk.decision import (
    ContentFormat,
    PollingOptions,
    Run,
    RunComparison,
    RunInformation,
    RunLog,
    RunResult,
    RunStatus,
)
from fico_sdk.errors import FicoError, InvalidError, IoError, NotFoundError, WaitError
from support import local

JSON_MANIFEST = "files: [main.py]\n"
"""The manifest of a Python workspace with JSON input and output."""

MULTI_FILE_MANIFEST = "files: [main.py]\nconfiguration:\n  content:\n    format: multi-file\n"
"""The manifest of a Python workspace with multi-file input and output."""

CREATED_AT = "2026-10-13T15:00:00.123456Z"

FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that checks right away and often, a few times."""

UNTIL_DONE = PollingOptions(initial_delay=0, delay=0.05, backoff=0, jitter=0, max_delay=0.05, max_duration=60)
"""Polling that waits for a real run, up to a minute."""

FAILED = "Run failed, please check logs for details."

unix_only = pytest.mark.skipif(sys.platform == "win32", reason="the workspaces are shell scripts, as in the Rust SDK")


def information(
    run_id: str,
    status: str,
    content_format: str = "json",
    created_at: str = CREATED_AT,
) -> dict[str, Any]:
    """Return the information file of a local run, as `create_run` writes it and the executor updates it."""
    return {
        "description": f"Local run created at {created_at}",
        "id": run_id,
        "metadata": {
            "application_id": "routing",
            "application_instance_id": "",
            "application_version_id": "",
            "created_at": created_at,
            "duration": 1250.5,
            "error": FAILED if status == "failed" else "",
            "execution_class": "local",
            "execution_duration": 1250.5,
            "experiment_id": "",
            "experiment_type": "",
            "format": {"input": {"type": content_format}, "output": {"type": content_format}},
            "initiated_at": created_at,
            "input_size": 18.0,
            "options": {
                "active_options": {"duration": "10s"},
                "options_summary": [{"name": "duration", "source": "run", "value": "10s"}],
                "request_options": {"duration": "10s"},
            },
            "output_size": 0.0,
            "queuing_disabled": True,
            "queuing_priority": 0,
            "run_type": {"type": "standard", "definition_id": "", "reference_id": ""},
            "runtime": "local",
            "secrets_collection_id": "",
            "status_v2": status,
            "tracking": {"cloned_run_id": "", "input_id": ""},
        },
        "name": f"local run {run_id}",
        "user_email": "",
        "console_url": "",
    }


class Workspace:
    """A workspace directory, `routing`, with its manifest, and a `Local` over the FICO home `home`."""

    def __init__(self, root: Path, home: Path, manifest: str = JSON_MANIFEST, detached: bool = False) -> None:
        self.root = root
        src = root / "routing"
        src.mkdir()
        (src / "workspace.yaml").write_text(manifest, encoding="utf-8")
        (src / "main.py").write_text("", encoding="utf-8")
        self.src = src.resolve()
        self.home = home
        self.local = local(home, detached=detached)

    def run_dir(self, run_id: str) -> Path:
        return self.src / ".fico" / "runs" / run_id

    def write(self, run_id: str, relative: str, contents: str) -> None:
        path = self.run_dir(run_id) / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8")

    def run(self, run_id: str, status: str, content_format: str = "json", created_at: str = CREATED_AT) -> None:
        """Write the information file of the run `run_id`."""
        self.write_information(run_id, information(run_id, status, content_format, created_at))

    def write_information(self, run_id: str, value: dict[str, Any]) -> None:
        self.write(run_id, f"{run_id}.json", json.dumps(value, indent=2))

    def information_file(self, run_id: str) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self.run_dir(run_id).joinpath(f"{run_id}.json").read_text(encoding="utf-8"))
        return value

    def wait(self, run_id: str) -> RunResult:
        """Wait for the run `run_id` to end, and return it."""
        return self.local.get_run(run_id=run_id, src=self.src, polling=UNTIL_DONE)


@pytest.fixture
def workspace(tmp_path: Path, home: Path) -> Workspace:
    """A JSON workspace, run attached."""
    return Workspace(tmp_path, home)


def finish_later(workspace: Workspace, run_id: str, status: str, delay: float) -> threading.Timer:
    """Replace the information file of the run `run_id` with one in `status` after `delay`, atomically."""

    def finish() -> None:
        directory = workspace.run_dir(run_id)
        temporary = directory / f"{run_id}.json.tmp"
        temporary.write_text(json.dumps(information(run_id, status)), encoding="utf-8")
        os.replace(temporary, directory / f"{run_id}.json")

    timer = threading.Timer(delay, finish)
    timer.start()
    return timer


def visual_asset(schema: str, label: str, content: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": label,
        "content_type": "json",
        "visual": {"schema": schema, "label": label, "type": "custom-tab"},
        "content": content,
    }


def write_visual_assets(workspace: Workspace, run_id: str) -> None:
    """Write the assets of the run `run_id`: a Plotly chart and a GeoJSON map."""
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [-73.9, 40.7]},
                "properties": {"name": "depot"},
            }
        ],
    }
    assets = {
        "assets": [
            visual_asset("plotly", "cost", {"data": [{"type": "bar", "y": [1, 2]}]}),
            visual_asset("geojson", "routes", geojson),
        ]
    }
    workspace.write(run_id, "outputs/assets.json", json.dumps(assets))


# get_run_information


def test_get_run_information_reads_the_run_with_its_metrics(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.write("local-a", "outputs/metrics.json", '{"metrics": {"cost": 12.5}}')

    found = workspace.local.get_run_information(run_id="local-a", src=workspace.src)

    expected = information("local-a", "succeeded")
    expected["metadata"]["metrics"] = {"cost": 12.5}
    assert found == RunInformation.from_dict(expected)
    assert found.metadata.status == RunStatus.SUCCEEDED


def test_get_run_information_takes_src_as_a_string(workspace: Workspace) -> None:
    workspace.run("local-a", "running")
    found = workspace.local.get_run_information(run_id="local-a", src=str(workspace.src))
    assert found.metadata.status == RunStatus.RUNNING


def test_a_registered_workspace_is_found_by_its_id_alone(workspace: Workspace) -> None:
    _core.local_register_workspace(workspace.local._inner, workspace.src, "routing", None)
    workspace.run("local-a", "succeeded")

    found = workspace.local.get_run_information(run_id="local-a", workspace_id="routing")

    assert found.id == "local-a"
    assert [run.id for run in workspace.local.list_runs(workspace_id="routing")] == ["local-a"]


def test_a_run_needs_a_workspace(workspace: Workspace) -> None:
    with pytest.raises(InvalidError):
        workspace.local.get_run_information(run_id="local-a")
    with pytest.raises(NotFoundError) as caught:
        workspace.local.get_run_information(run_id="local-a", workspace_id="missing")
    assert (caught.value.kind, caught.value.id) == ("local workspace", "missing")


def test_a_missing_run_is_not_found(workspace: Workspace) -> None:
    calls: list[Callable[[], object]] = [
        lambda: workspace.local.get_run(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.get_run_information(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.get_run_input(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.get_run_logs(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.get_run_visuals(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.clone_run(run_id="local-zz", src=workspace.src),
        lambda: workspace.local.compare_runs(run_ids=["local-zz"], src=workspace.src),
    ]
    for call in calls:
        with pytest.raises(NotFoundError) as caught:
            call()
        assert (caught.value.kind, caught.value.id) == ("local run", "local-zz")


def test_a_run_id_never_leaves_the_runs_directory(workspace: Workspace) -> None:
    with pytest.raises(InvalidError, match="not a valid local run ID"):
        workspace.local.get_run(run_id="../escape", src=workspace.src)


def test_a_corrupt_information_file_is_an_io_error(workspace: Workspace) -> None:
    workspace.write("local-a", "local-a.json", "not json")
    with pytest.raises(IoError) as caught:
        workspace.local.get_run_information(run_id="local-a", src=workspace.src)
    assert caught.value.path == workspace.run_dir("local-a") / "local-a.json"


# get_run


def test_get_run_returns_a_succeeded_run_with_its_json_output(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.write("local-a", "outputs/solutions/solution.json", '{"routes": [1, 2]}')

    result = workspace.local.get_run(run_id="local-a", src=workspace.src)

    assert isinstance(result, RunResult)
    assert result.id == "local-a"
    assert result.metadata.status == RunStatus.SUCCEEDED
    assert result.output == {"routes": [1, 2]}
    assert result.error_log is None


def test_get_run_returns_a_failed_run_with_its_error(workspace: Workspace) -> None:
    workspace.run("local-a", "failed")
    result = workspace.local.get_run(run_id="local-a", src=workspace.src)
    assert result.metadata.status == RunStatus.FAILED
    assert result.error_log is not None
    assert result.error_log.error == FAILED
    assert result.output is None


def test_get_run_copies_multi_file_output_into_output_dir(tmp_path: Path, home: Path) -> None:
    workspace = Workspace(tmp_path, home, MULTI_FILE_MANIFEST)
    workspace.run("local-a", "succeeded", "multi-file")
    workspace.write("local-a", "outputs/solutions/plan/routes.csv", "route,stops\n1,3\n")
    output_dir = tmp_path / "out"

    result = workspace.local.get_run(run_id="local-a", src=workspace.src, output_dir=output_dir)

    assert result.output is None
    assert (output_dir / "plan" / "routes.csv").read_text(encoding="utf-8") == "route,stops\n1,3\n"


def test_get_run_polls_until_the_run_ends(workspace: Workspace) -> None:
    workspace.run("local-a", "running")
    timer = finish_later(workspace, "local-a", "succeeded", 0.2)
    polling = PollingOptions(initial_delay=0, delay=0.02, backoff=0, jitter=0, max_delay=0.02, max_duration=30)
    try:
        result = workspace.local.get_run(run_id="local-a", src=workspace.src, polling=polling)
    finally:
        timer.join()
    assert result.metadata.status == RunStatus.SUCCEEDED


def test_get_run_stops_polling_when_it_runs_out_of_tries(workspace: Workspace) -> None:
    workspace.run("local-a", "running")
    with pytest.raises(WaitError):
        workspace.local.get_run(run_id="local-a", src=workspace.src, polling=FAST)


# get_run_input


def test_get_run_input_returns_json_input(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.write("local-a", "inputs/input.json", '{"vehicles": 2}')
    assert workspace.local.get_run_input(run_id="local-a", src=workspace.src) == {"vehicles": 2}


def test_get_run_input_is_none_for_json_input_never_written(workspace: Workspace) -> None:
    workspace.run("local-a", "queued")
    assert workspace.local.get_run_input(run_id="local-a", src=workspace.src) is None


def test_get_run_input_copies_multi_file_input_into_output_dir(tmp_path: Path, home: Path) -> None:
    workspace = Workspace(tmp_path, home, MULTI_FILE_MANIFEST)
    workspace.run("local-a", "succeeded", "multi-file")
    workspace.write("local-a", "inputs/orders.csv", "order,weight\n1,4\n")
    output_dir = tmp_path / "in"

    assert workspace.local.get_run_input(run_id="local-a", src=workspace.src, output_dir=output_dir) is None
    assert (output_dir / "orders.csv").read_text(encoding="utf-8") == "order,weight\n1,4\n"

    with pytest.raises(InvalidError, match="output_dir"):
        workspace.local.get_run_input(run_id="local-a", src=workspace.src)


# get_run_logs


def test_get_run_logs_reads_the_logs(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.write("local-a", "logs/logs.log", "solving\ndone\n")
    logs = workspace.local.get_run_logs(run_id="local-a", src=workspace.src)
    assert logs == RunLog(log="solving\ndone\n")


def test_get_run_logs_of_a_run_without_logs_are_empty(workspace: Workspace) -> None:
    workspace.run("local-a", "queued")
    assert workspace.local.get_run_logs(run_id="local-a", src=workspace.src).log == ""


def test_get_run_logs_polls_until_the_run_ends(workspace: Workspace) -> None:
    workspace.run("local-a", "running")
    with pytest.raises(WaitError):
        workspace.local.get_run_logs(run_id="local-a", src=workspace.src, polling=FAST)
    timer = finish_later(workspace, "local-a", "failed", 0.1)
    polling = PollingOptions(initial_delay=0, delay=0.02, backoff=0, jitter=0, max_delay=0.02, max_duration=30)
    try:
        assert workspace.local.get_run_logs(run_id="local-a", src=workspace.src, polling=polling).log == ""
    finally:
        timer.join()


# list_runs


def test_list_runs_lists_the_newest_first(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded", created_at="2026-10-13T15:00:00.000000Z")
    workspace.run("local-b", "failed", created_at="2026-10-14T15:00:00.000000Z")
    workspace.write("not-a-run", "notes.txt", "skipped")

    runs = workspace.local.list_runs(src=workspace.src)

    assert all(isinstance(run, Run) for run in runs)
    assert [(run.id, run.status) for run in runs] == [("local-b", RunStatus.FAILED), ("local-a", RunStatus.SUCCEEDED)]


def test_list_runs_with_a_status(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.run("local-b", "failed")
    runs = workspace.local.list_runs(src=workspace.src, status=RunStatus.FAILED)
    assert [run.id for run in runs] == ["local-b"]


def test_list_runs_of_a_workspace_without_runs_is_empty(workspace: Workspace) -> None:
    assert workspace.local.list_runs(src=workspace.src) == []


def test_list_runs_refuses_the_unknown_status(workspace: Workspace) -> None:
    with pytest.raises(ValueError) as caught:
        workspace.local.list_runs(src=workspace.src, status=RunStatus.UNKNOWN)
    assert not isinstance(caught.value, FicoError)


# compare_runs


def test_compare_runs_compares_fields_and_metrics(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    workspace.write("local-a", "outputs/metrics.json", '{"metrics": {"cost": 12.5}}')
    other = information("local-b", "failed")
    other["name"] = "Tuesday"
    workspace.write_information("local-b", other)
    workspace.write("local-b", "outputs/metrics.json", '{"metrics": {"cost": 14.0}}')

    comparison = workspace.local.compare_runs(run_ids=["local-b", "local-a"], src=workspace.src)

    assert isinstance(comparison, RunComparison)
    assert comparison.run_ids == ["local-b", "local-a"]
    name = comparison.information["name"]
    assert name.has_differences
    assert name.values == {"local-a": "local run local-a", "local-b": "Tuesday"}
    assert comparison.metrics is not None
    assert comparison.metrics["cost"].values == {"local-a": 12.5, "local-b": 14.0}
    assert not comparison.information["user_email"].has_differences


def test_compare_runs_checks_the_run_ids(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    for run_ids in ([], ["local-a", "local-a"], [f"local-{n}" for n in range(21)]):
        with pytest.raises(InvalidError):
            workspace.local.compare_runs(run_ids=run_ids, src=workspace.src)


# get_run_visuals


def test_get_run_visuals_renders_the_visual_assets(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    write_visual_assets(workspace, "local-a")

    paths = workspace.local.get_run_visuals(run_id="local-a", src=workspace.src)

    visuals = workspace.run_dir("local-a") / "visuals"
    assert all(isinstance(path, Path) and path.is_absolute() for path in paths)
    assert [path.name for path in paths] == ["cost.html", "routes.html"]
    assert all(path.samefile(visuals / path.name) for path in paths)
    assert '"type":"bar"' in paths[0].read_text(encoding="utf-8")
    assert '"name":"depot"' in paths[1].read_text(encoding="utf-8")


def test_get_run_visuals_of_a_run_that_has_not_ended_is_empty(workspace: Workspace) -> None:
    workspace.run("local-a", "running")
    write_visual_assets(workspace, "local-a")
    assert workspace.local.get_run_visuals(run_id="local-a", src=workspace.src) == []
    assert not (workspace.run_dir("local-a") / "visuals").exists()


# create_run and clone_run: the checks before a run starts


def test_create_run_needs_exactly_one_input(workspace: Workspace, tmp_path: Path) -> None:
    input_file = tmp_path / "input.json"
    input_file.write_text('{"vehicles": 2}', encoding="utf-8")
    with pytest.raises(InvalidError, match="exactly one"):
        workspace.local.create_run(src=workspace.src)
    with pytest.raises(InvalidError, match="exactly one"):
        workspace.local.create_run(src=workspace.src, input={"vehicles": 2}, input_file=input_file)
    assert not (workspace.src / ".fico").exists()


def test_create_run_checks_the_input_against_the_content_format(workspace: Workspace, tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    with pytest.raises(InvalidError, match="multi-file"):
        workspace.local.create_run(src=workspace.src, input_dir=input_dir)
    with pytest.raises(InvalidError, match="multi-file"):
        workspace.local.create_run(src=workspace.src, input={}, content_format=ContentFormat.MULTI_FILE)
    with pytest.raises(InvalidError, match="JSON object"):
        workspace.local.create_run(src=workspace.src, input=[1, 2])  # type: ignore[arg-type]
    assert not (workspace.src / ".fico").exists()


def test_create_run_refuses_the_unknown_content_format(workspace: Workspace) -> None:
    with pytest.raises(ValueError) as caught:
        workspace.local.create_run(src=workspace.src, input={}, content_format=ContentFormat.UNKNOWN)
    assert not isinstance(caught.value, FicoError)


def test_create_run_needs_a_workspace(workspace: Workspace) -> None:
    with pytest.raises(InvalidError):
        workspace.local.create_run(input={})
    with pytest.raises(NotFoundError):
        workspace.local.create_run(workspace_id="missing", input={})


def test_clone_run_takes_at_most_one_input(workspace: Workspace, tmp_path: Path) -> None:
    workspace.run("local-a", "succeeded")
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    with pytest.raises(InvalidError, match="exactly one"):
        workspace.local.clone_run(run_id="local-a", src=workspace.src, input={}, input_dir=input_dir)


def test_clone_run_needs_an_input_to_reuse(workspace: Workspace) -> None:
    workspace.run("local-a", "succeeded")
    with pytest.raises(InvalidError, match="no input to clone"):
        workspace.local.clone_run(run_id="local-a", src=workspace.src)
